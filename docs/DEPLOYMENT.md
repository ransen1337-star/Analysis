# Cortex deployment

## Native installations

Python 3.12+ is required. Node 22 is needed only when building the optional WebUI.
Copy `.env.example` to `.env` if you want environment overrides; the launcher
loads it automatically, and shell-provided variables take precedence.

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r main/requirements.lock
npm ci --prefix webui
npm run build --prefix webui
python start.py
```

The application opens at `/console/`; the root redirects to API documentation.
Configuration definitions and defaults are in `main/config/schema.py`. Values,
credentials, layouts, request history and restore state remain in `.cortex/`, or
the absolute directory specified by `CORTEX_STATE_DIR`.

macOS Intel and Apple Silicon: install Cairo with `brew install cairo`, or select
Chromium and use an installed Chrome/Chromium/Edge. Both Homebrew locations are
searched. Browser paths containing spaces are supported.

Linux: install `libcairo2 fontconfig fonts-noto-cjk`, or use Chromium. Windows:
Chrome and Edge are searched in system and user installation locations; use a
browser path in Settings if auto-detection fails. SVG output does not require a
PNG renderer. The supplied CJK fallback font is used for outlined card text.

resvg is optional. Install the matching binary from the official
[linebender/resvg releases](https://github.com/linebender/resvg/releases), put it on
PATH or set `CORTEX_RESVG_PATH`. Auto uses resvg first for compatible static cards,
then falls back to CairoSVG or Chromium if rendering fails. Blur requires
Chromium. An explicitly selected renderer reports errors instead of changing
backend silently.

## Standalone API

Delete `webui/` and `main/webui_bridge.py`, or build a core bundle:

```sh
python scripts/build_release.py --core
```

The core bundle contains neither directory nor bridge. Start with `python
start.py`. Business APIs and `/docs` require no sign-in or API key, including for
remote clients when the listen address permits them. Previously saved access
credentials and request history are not deleted or loaded. Setting
`CORTEX_WEBUI_ENABLED=0` also disables the installed extension, but leaves its
files in place. An installed extension that fails to load causes startup to fail.

## Docker

Run these commands from the repository root. The default image builds for the
host architecture; use `docker buildx build --platform linux/amd64,linux/arm64`
with an appropriate registry output for multi-architecture publishing.

```sh
cp .env.example .env
docker compose -f deploy/compose.yaml build
# Bootstrap the shared administrator password before starting the LAN-mode WebUI.
docker compose -f deploy/compose.yaml run --rm cortex python start.py --set-admin-password
docker compose -f deploy/compose.yaml up -d
```

The Compose service reads the optional root `.env` file while pinning the
container state directory and deployment mode. Open `http://localhost:8000/console/` and sign in. The named volume is owned by the
non-root service account and persists across image replacement. The default
port publishes only on the host loopback interface. Change the port mapping and
configure access policy explicitly for LAN/public service. Use an HTTPS reverse
proxy and trusted proxy addresses for public mode.

For API-only containers, set `CORTEX_WEBUI_ENABLED=0`; no administrator bootstrap
is needed. Containers disable in-place update/restore and are updated by replacing
the image. No single-platform GPU result implies support inside Docker Desktop.

Linux NVIDIA with NVIDIA Container Toolkit:

```sh
docker compose -f deploy/compose.yaml -f deploy/compose.nvidia.yaml up -d
```

Linux Intel/AMD with DRM render nodes:

```sh
export RENDER_GID=$(stat -c %g /dev/dri/renderD128)
export VIDEO_GID=$(stat -c %g /dev/dri/card0)
docker compose -f deploy/compose.yaml -f deploy/compose.dri.yaml up -d
```

The GPU examples explicitly disable Chromium's process sandbox inside the
non-root container. Native installations keep it enabled. Device mapping and
drivers do not prove acceleration: Settings reports Chromium's rasterization
status and renderer identity, rejecting software-only rasterizers. GPU examples
use Auto, so CPU remains available when hardware rasterization is unavailable.
Choose GPU to require hardware and receive an explicit error on failure.

## Performance controls

Renderer, execution device and image quality are separate choices. CPU renderers
cannot be combined with forced GPU execution. GPU rendering uses Chromium;
NVIDIA, Intel, AMD and Apple adapters use the same capability probe. Arbitrary
multi-GPU selection is not exposed because the browser selects its adapter.

Energy saving uses one render. Balanced caps at four; throughput caps at eight.
Automatic budgets additionally obey effective CPU affinity/quota and available
memory, reserving an initial 512 MiB per concurrent render. Custom retains the
1–32 range. API concurrency is independent from image concurrency. Legacy
explicit concurrency/GPU settings retain their meaning when migrated.

## Packaging and checks

```sh
npm run build --prefix webui
python -m unittest discover -s tests -v
python scripts/build_release.py
python scripts/build_release.py --core
python scripts/check_bundles.py
```

Full bundles include the extension backend and compiled UI. Restore snapshots
include extension files through the bridge's packaging contract. Missing required
files reject the bundle before activation. Runtime data is not included or
rolled back. CI checks Linux, macOS and Windows, plus a Docker startup smoke.
GPU drivers and both Mac architectures require real-machine verification.
