# Changelog

All notable changes to Cortex are documented in this file.

## Unreleased

- 每周及手动构建各平台的 Python 离线依赖包，按锁文件哈希发布依赖镜像，并校验压缩包与每个 wheel 的 SHA-256。
- 更新前比较当前环境与锁文件；依赖无变化时跳过安装，仅为新增或版本变化的依赖创建隔离环境，支持选择 GitHub 依赖包或 HTTPS pip 软件源。
- 更新界面加入阶段进度、滚动视差与品牌重启动画；确认新服务启动后结束动画并刷新页面。
- 左侧栏增加 GitHub 链接与需要确认的停止服务入口。
- 修复 Windows 发布包及恢复快照的路径格式，保持文件完整性清单跨平台可用。
- 修复多次更新后旧依赖元数据可能覆盖当前版本判断的问题，补齐依赖源、完整性和启动失败的中文提示。
- 未配置自定义 CA 时复用当前 Python 的证书包，避免因证书路径缺失导致依赖安装失败。

## 1.2.0

发布日期：2026-12-01

### 修复

- 修复错误弹窗二次翻译导致中文错误原因被统一替换为“操作未能完成”的问题。
- 补全设置、访问模式、GPU 压测与表单校验的中文提示，明确字段及有效范围。
- 修复通用视频解析 API 在访问策略与统计识别阶段引用旧模块的问题。
- 修复设置校验异常中异常对象无法序列化的问题。
- 修复抖音默认卡片指标间距和编辑台默认布局显示问题。
- 修复自动发布流程仅生成完整包、遗漏纯核心安装包的问题。

### 改进

- 压测改为固定请求次数，展示实时完成量、吞吐、延迟和 CPU／内存占用，重新组织测试报告。
- 调用统计合并为实时面板，使用记录支持即时筛选，响应时间采用更易读的单位。
- 设置页重新归类服务、网络、平台凭据、外观、渲染和性能选项，减少重复个人偏好控件。
- 自动保存状态加入独立容器与过渡效果，重启地址和待生效信息统一进入提示区域。
- 统一整理此前尚未正式发布的扩展化、配置集中管理、HeroUI、教程与更新恢复功能。

### 文件完整性

- 完整版与纯核心源码包的 release.json 均记录每个发布文件的 SHA-256。
- 更新安装在激活前检查文件清单、文件是否存在及内容哈希；损坏的版本不会被激活。
- 恢复快照记录文件哈希，并继续支持读取旧版未带逐文件清单的恢复点。
- 可在解压后的发布目录执行 python -m main.core.integrity 手动校验全部发布文件；安装包整体 SHA-256 校验继续保留。

### 验证范围

- 本地验证覆盖前端构建、错误反馈回归、核心受影响路径和文件完整性校验。
- 各显卡与跨系统组合仍以实际运行结果为准，不将未实测硬件标记为通过。

### 此前未发布的功能

- Server-owned platform layout schemes with draggable elements, protected defaults and immediate application to all card request entry points.
- Explicit `[release]` pushes now validate the versioned changelog and publish both checked source bundles automatically.

### Added

- Compact API key/log tables and analytics layout with chart mode switching and shared pagination.
- A pure white restart screen that animates the repository logo and returns after reconnection.

- API management with platform scopes, per-key quotas and concurrency, plus a local-only default without API quotas.
- Persistent API request history, shared filters, request trends, platform distribution and response statistics.
- Short settings/editor sections, visible save actions and bounded page layouts.

- A React/HeroUI v3 WebUI with a workbench, per-platform card presets, settings and interactive API reference.
- Bilingual light/dark themes, bundled UI fonts, native server card fonts and compact responsive editor panes.
- Card content, JSON, typography, cover geometry, blur, fade, opacity and sheen controls with browser-local presets.
- Configurable local, LAN and public access with administrator sessions, CSRF protection and revocable API keys.
- Official release bundles with isolated Python environments, startup verification and restore-point rollback.
- Cross-platform CI checks and a release packaging workflow.

### Fixed

- Chinese card text uses portable glyph outlines with a bundled CJK fallback for SVG and PNG.

- Saved configuration no longer inherits stale locally injected environment variables after restart.
- Private GitHub repository metadata is rejected and language bars use actual byte counts.
- Image downloads enforce platform domains, public destinations, redirect checks, raster types and size limits.
- Card icons are restored from controlled names; platform ICO assets are converted to PNG.
- Update polling no longer refetches GitHub quota and version metadata on every tick.

## 1.1.0

### Added

- Public GitHub repository analysis with repository metrics, languages, license details, and contributor summaries.
- GitHub share cards in transparent Cortex style and GitHub's official OpenGraph image style.
- GitHub API rate-limit endpoint with authentication, remaining-budget, and reset-time information.
- CairoSVG PNG rendering, configurable Chromium GPU rendering, and process-local render concurrency metrics.

### Improved

- PNG output now preserves transparent corners and avoids starting a browser for the default renderer.
- HTTP clients tolerate malformed local proxy exclusions such as `NO_PROXY=::1`.

## 1.0.0

### Added

- Startup version checks against the remote `PROJECT_VERSION`.
- Clear terminal states for current, update available, local ahead, and unavailable version checks.
- A terminal changelog displayed after the startup version status.

## 0.5.0

### Added

- Bilibili and Douyin public video analysis endpoints with a shared API response model.
- SVG and PNG share-card rendering with performance, balanced, and quality PNG presets.
- Share-card asset proxying and configurable card font support.

### Improved

- URL normalization for public Bilibili and Douyin share links.
- Runtime configuration for the host and port used by the local service.
