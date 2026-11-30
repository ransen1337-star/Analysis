#!/usr/bin/env python3
"""Probe and stress-test Cortex PNG renderers using a local synthetic SVG."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from main.services.share_card import rasterizer
from main.services.share_card.hardware import resources, recommended_concurrency

SVG = '''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<defs><linearGradient id="g"><stop stop-color="#14253d"/><stop offset="1" stop-color="#2876a8"/></linearGradient></defs>
<rect width="1200" height="630" rx="32" fill="url(#g)"/><circle cx="1030" cy="120" r="170" fill="#65c7e8" opacity=".22"/>
<text x="72" y="190" fill="white" font-size="54" font-family="sans-serif">Cortex renderer benchmark</text>
<text x="72" y="280" fill="#d8ecf5" font-size="28">Synthetic local workload · no network access</text>
<path d="M72 350h1056" stroke="#ffffff" stroke-opacity=".35" stroke-width="2"/><text x="72" y="430" fill="white" font-size="25">PNG • 1200 × 630 • balanced preset</text></svg>'''


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1)], 2)


def run_worker(renderer: str, request_count: int, preset: str, progress=None) -> dict:
    durations: list[float] = []
    errors: dict[str, int] = {}
    for _ in range(request_count):
        started = time.perf_counter()
        try:
            rasterizer.render_share_card_png_bytes(SVG, png_preset=preset)
            durations.append((time.perf_counter() - started) * 1000)
            if progress:
                progress(durations[-1])
        except Exception as error:  # Keep testing to produce a useful report.
            message = str(error) or type(error).__name__
            errors[message] = errors.get(message, 0) + 1
            if progress:
                progress(None)
    return {"renderer": renderer, "samples": len(durations), "errors": errors,
            "latency_ms": {"min": round(min(durations), 2) if durations else None,
                           "average": round(statistics.mean(durations), 2) if durations else None,
                           "p50": percentile(durations, .50), "p95": percentile(durations, .95),
                           "max": round(max(durations), 2) if durations else None}}


def benchmark(renderer: str, workers: int, requests: int, preset: str, *, device="cpu", progress=None) -> dict:
    original_get_setting = rasterizer.get_setting
    original_resolve = rasterizer.resolve_share_card_renderer
    original_requested = rasterizer.requested_device
    original_gpu_enabled = rasterizer.is_share_card_gpu_enabled
    original_metrics = rasterizer.RENDER_METRICS
    original_semaphore = rasterizer.RENDER_SEMAPHORE
    original_concurrency = rasterizer.RENDER_CONCURRENCY
    settings = {"renderer": renderer, "device": device, "render_timeout": 300,
                "render_queue_timeout": 300, "browser_path": "", "browser_sandbox": False,
                "default_preset": preset}
    rasterizer.get_setting = lambda key, default=None: settings.get(key, default)
    rasterizer.resolve_share_card_renderer = lambda: renderer
    rasterizer.requested_device = lambda: device
    rasterizer.is_share_card_gpu_enabled = lambda: device == "gpu"
    rasterizer.RENDER_METRICS = rasterizer.ShareCardRenderMetrics()
    rasterizer.RENDER_CONCURRENCY = max(1, workers)
    from threading import BoundedSemaphore
    rasterizer.RENDER_SEMAPHORE = BoundedSemaphore(max(1, workers))
    per_worker = [requests // workers + (1 if index < requests % workers else 0) for index in range(workers)]
    start = time.perf_counter()
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run_worker, renderer, count, preset, progress) for count in per_worker]
            rows = [future.result() for future in as_completed(futures)]
    finally:
        rasterizer.get_setting = original_get_setting
        rasterizer.resolve_share_card_renderer = original_resolve
        rasterizer.requested_device = original_requested
        rasterizer.is_share_card_gpu_enabled = original_gpu_enabled
        rasterizer.RENDER_METRICS = original_metrics
        rasterizer.RENDER_SEMAPHORE = original_semaphore
        rasterizer.RENDER_CONCURRENCY = original_concurrency
    elapsed = time.perf_counter() - start
    samples = sum(row["samples"] for row in rows)
    errors = {}
    for row in rows:
        for message, count in row["errors"].items():
            errors[message] = errors.get(message, 0) + count
    latencies = [row["latency_ms"] for row in rows if row["samples"]]
    weighted_average = sum(row["latency_ms"]["average"] * row["samples"] for row in rows if row["samples"]) / samples if samples else None
    attempted = samples + sum(errors.values())
    return {"renderer": renderer, "workers": workers, "requested_requests": requests,
            "elapsed_seconds": round(elapsed, 2), "samples": samples,
            "attempted": attempted,
            "throughput_per_second": round(attempted / elapsed, 2) if elapsed else 0,
            "errors": errors, "success_rate_percent": round(samples / (samples + sum(errors.values())) * 100, 2) if samples + sum(errors.values()) else 0,
            "latency_ms": {"average": round(weighted_average, 2) if weighted_average is not None else None,
                           "p95_worst_worker": max((item["p95"] for item in latencies if item["p95"] is not None), default=None),
                           "max_worst_worker": max((item["max"] for item in latencies if item["max"] is not None), default=None)}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--renderer", choices=("resvg", "cairosvg", "chromium"), default="cairosvg")
    parser.add_argument("--device", choices=("cpu", "gpu"), default="cpu")
    parser.add_argument("--preset", choices=("performance", "balanced", "quality"), default="balanced")
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".cortex" / "reports")
    args = parser.parse_args()
    if not 1 <= args.requests <= 10000:
        parser.error("--requests must be from 1 to 10000")
    if not 1 <= args.workers <= 64:
        parser.error("--workers must be from 1 to 64")
    if args.device == "gpu" and args.renderer != "chromium":
        parser.error("GPU testing requires Chromium")

    progress_file = os.environ.get("CORTEX_RENDERER_STRESS_PROGRESS")

    def report_progress(current: str, completed: int, total: int, *, requests=0, elapsed=0, errors=0) -> None:
        if progress_file:
            try:
                Path(progress_file).write_text(json.dumps({"current": current, "progress": completed, "total": total, "requests": requests, "elapsed": round(elapsed, 1), "errors": errors}), encoding="utf-8")
            except OSError:
                pass

    started = time.monotonic()
    detected = resources()
    detected["recommended_concurrency"] = recommended_concurrency()
    browser = None
    try:
        browser = rasterizer.resolve_share_card_browser_path()
    except rasterizer.ShareCardRenderError:
        pass
    detected["renderers"] = {"resvg": bool(rasterizer.resolve_resvg_path()),
                              "cairosvg": rasterizer.cairosvg is not None,
                              "chromium": bool(browser)}
    report_progress("准备渲染器", 0, args.requests, elapsed=0)
    print(f"正在准备：{args.renderer} · {args.workers} 并发 · {args.device}", flush=True)
    available = bool(detected["renderers"].get(args.renderer))
    if not available:
        parser.error(f"{args.renderer} is not detected on this device")
    counters = {"requests": 0, "errors": 0, "latencies": []}
    counter_lock = Lock()
    last_progress_write = [0.0]
    last_log_write = [0.0]

    def update_request(latency):
        with counter_lock:
            if latency is None:
                counters["errors"] += 1
            else:
                counters["requests"] += 1
                counters["latencies"].append(latency)
            now = time.monotonic()
            if now - last_progress_write[0] >= .25 or counters["requests"] + counters["errors"] >= args.requests:
                last_progress_write[0] = now
                report_progress(f"渲染中 · {counters['requests']} / {args.requests}", counters["requests"] + counters["errors"], args.requests,
                                requests=counters["requests"], elapsed=now - started,
                                errors=counters["errors"])
            if now - last_log_write[0] >= 2:
                last_log_write[0] = now
                print(f"进度：已成功 {counters['requests']} 次 · {counters['requests'] / max(now - started, .001):.1f} 次/秒 · 已用 {now - started:.0f} 秒", flush=True)

    print(f"开始压测：{args.renderer} · {args.workers} 并发 · {args.requests} 次请求 · {args.preset} · {args.device}", flush=True)
    run = benchmark(args.renderer, args.workers, args.requests, args.preset, device=args.device, progress=update_request)
    runs = [run]
    checks = {name: {"installed": bool(detected["renderers"].get(name)), "tested": name == args.renderer,
                     "usable": name == args.renderer and run["samples"] > 0,
                     "error": "" if name == args.renderer and run["samples"] > 0 else ("Not selected" if name != args.renderer else "; ".join(run["errors"]))}
              for name in ("resvg", "cairosvg", "chromium")}
    report_progress("测试完成", args.requests, args.requests, requests=run["samples"], elapsed=run["elapsed_seconds"], errors=sum(run["errors"].values()))

    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "host": {"platform": detected["platform"], "architecture": detected["architecture"], "cpu_cores": detected["cpu_cores"], "available_memory_mb": detected["available_memory_mb"], "recommended_concurrency": detected["recommended_concurrency"]},
              "configuration": {"preset": args.preset, "requests": args.requests, "workers": args.workers, "renderer": args.renderer, "device": args.device},
              "renderer_count": {"configured_choices": 4, "actual_render_engines": 3, "installed": sum(s["installed"] for s in checks.values()), "usable": sum(s["usable"] for s in checks.values())},
              "gpu": {"available": args.device == "gpu", "reason": "GPU acceleration selected for this run" if args.device == "gpu" else "CPU selected for this run"},
              "renderers": checks, "runs": runs}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / f"renderer-stress-{stamp}.json"
    md_path = args.output_dir / f"renderer-stress-{stamp}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Cortex 渲染器压力测试报告", "", f"生成时间：{report['generated_at']}", "", f"测试渲染器：**{args.renderer}** · {'通过' if run['samples'] else '失败'}", "", "## 渲染器状态", "", "| 渲染器 | 已安装 | 测试 | 结果 |", "|---|---:|---:|---|"]
    for name, status in checks.items():
        lines.append(f"| {name} | {'是' if status['installed'] else '否'} | {'通过' if status['usable'] else '未选择' if not status['tested'] else '失败'} | {status['error'] or '正常'} |")
    lines += ["", f"GPU 光栅化：**{'可用' if report['gpu'].get('available') else '不可用'}** — {report['gpu'].get('reason') or 'Chromium 已启用硬件光栅化'}。", "", "## 压测结果", "", "| 渲染器 | 并发 | 请求数 | 次/秒 | 成功率 | 平均延迟（ms） | P95（ms）* | 最大延迟（ms）* |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in runs:
        lines.append(f"| {row['renderer']} | {row['workers']} | {row['attempted']} | {row['throughput_per_second']} | {row['success_rate_percent']}% | {row['latency_ms']['average'] if row['latency_ms']['average'] is not None else '—'} | {row['latency_ms']['p95_worst_worker'] if row['latency_ms']['p95_worst_worker'] is not None else '—'} | {row['latency_ms']['max_worst_worker'] if row['latency_ms']['max_worst_worker'] is not None else '—'} |")
    lines += ["", "* P95 和最大延迟按并发工作线程中的较大值统计。", "", "### 说明", "", f"使用本地合成 SVG 完成 {args.requests} 次渲染请求，采用 {args.workers} 个并发工作线程。测试不会访问外部服务，也不会保存或修改应用配置。", ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"所选渲染器 {args.renderer}：{'可用' if run['samples'] else '失败'}")
    for name, status in checks.items():
        print(f"  {name}：{'可用' if status['usable'] else '不可用'}{'：' + status['error'] if status['error'] else ''}")
    print(f"Markdown 报告：{md_path}")
    print(f"JSON 报告：{json_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
