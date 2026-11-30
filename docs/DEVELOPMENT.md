# Development and deployment

Requires Python 3.12+ and Node.js 22 for frontend development. Installed release bundles include the compiled UI and do not require Node.js.

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r main/requirements.lock
cp .env.example .env  # optional; uncomment only the settings you need
npm ci --prefix webui
npm run build --prefix webui
python start.py
```

Open `/console/`. For frontend development, run `npm run dev --prefix webui` alongside the backend. Vite proxies API requests to port 8000. Existing parsing endpoints, `/docs`, and `/openapi.json` remain available subject to the configured access policy.

## Rendering and fonts

Install Cairo (`brew install cairo` on macOS, `apt install libcairo2` on Ubuntu), or install Chrome/Chromium and select Chromium in settings. Missing Cairo no longer prevents the application from loading. If no configured PNG renderer is available, SVG still works and PNG reports the missing dependency.

The UI ships its own fixed font. Card fonts are read from the server's system fonts, including macOS font assets, Windows machine/user font directories and registry, and Linux Fontconfig paths. Card text is converted to SVG glyph outlines at the output boundary, preserving the selected system family and using the bundled Noto Sans SC font for missing glyphs. SVG previews and downloaded SVG/PNG cards therefore keep Chinese text intact on machines without CJK fonts. The font is distributed under the SIL Open Font License in `main/assets/fonts/`. Image blur and custom-font PNG output continue to use Chromium.

The editor adjusts positions and cover effects without editing request content. Server-owned layouts live in `CORTEX_STATE_DIR/card-layouts.json`, separately for Bilibili, Douyin and GitHub. Built-in `default` layouts are immutable in both UI and API. Copy a layout, drag individual elements or enter coordinates, then save and apply; selection and styles survive browser changes and service restarts. Active styles apply at the shared SVG builder and console rendering boundary, so local calls, keyed API calls and the workbench use the same platform layout immediately. GitHub official-preview requests use Cortex rendering when a custom GitHub layout is active. The editor preview is isolated from the active layout, allowing changes to be reviewed before applying. Global changes require administrator privileges, even when guest editing/preview is enabled. Schemes store only styles and offsets, never titles, authors or request data. No font upload is offered. Public image inputs are restricted to the existing platform CDNs and GitHub image domains; unsupported hosts are rejected or omitted rather than fetched as arbitrary URLs. Approved HTTPS CDN names also support the `198.18.0.0/16` synthetic DNS range used by local VPN resolvers; loopback, LAN and link-local destinations remain blocked.

## Access modes

The default local mode binds to `127.0.0.1`, rejects remote requests and allows local administration without signing in. For remote use, first set an administrator password in local settings or through the local command:

```bash
python start.py --set-admin-password
```

Then select LAN or Public mode in settings, save and restart. LAN mode accepts private network peers; Public mode requires an HTTPS public origin and an explicit trusted proxy IP/CIDR. Deploy a TLS reverse proxy in front of Cortex and preserve the Host header. The application never treats a loopback proxy connection as an authenticated administrator in remote modes. Public UI pages may be served to guests, but test/editor/docs permissions default to disabled. External API access defaults to disabled: only direct local requests are accepted, without keys or API quotas. Enable it in API management to require keys on every public API request, including local requests. Remote access additionally requires LAN or Public network mode. Administrator-only management routes never accept public API keys.

The launcher reads an optional project `.env` before configuration initialization. Start with `.env.example`; only uncomment values you want to set. Existing shell variables override `.env`, which overrides saved settings and defaults. Effective environment overrides are shown in the UI. `CORTEX_ENV_FILE` can select another file. Keep credentials in the ignored `.env`, never in the tracked example. Settings become active after restart; configuration, credentials and update state live in `.cortex/` (or the absolute `CORTEX_STATE_DIR`). Keep this state directory persistent and writable by only the service account.

API keys are created in API management and displayed once. Each key has an All, Douyin, Bilibili or GitHub scope, an enabled state, requests per minute and a concurrency limit. Changes take effect immediately. Zero means unlimited; a shared total API concurrency limit still applies. Excess requests return 429 without queuing. PNG render concurrency remains a separate resource limit and requires a restart when changed. Use `Authorization: Bearer ctx_…` for programmatic requests. Keys are hashed at rest and can be revoked. Browser administrator sessions expire after 12 hours; writes require the CSRF token provided by the session endpoint. Password changes revoke browser sessions. Guest editor/tool requests are limited to 30 per minute per peer; login attempts are limited to 5 per minute. Public API limits apply per key. Behind a proxy, configure trusted IP/CIDRs; usage records walk the forwarded chain to the first untrusted client address.

API management, Analytics and Usage history use a compact toolbar, continuous table surface and fixed pagination. Analytics and Usage history share time, platform, key, result, IP and endpoint filters. Analytics can switch between area and bar trends. Request history is stored in `.cortex/usage.sqlite3` (SQLite WAL), retained for 30 days with a 100,000-record cap. Logs include successful and rejected public API calls, but exclude console administration and tools. URLs/query strings and raw API keys are not logged. Response time measures server handling through response headers; it excludes client download time. Use one application worker so API concurrency and frequency limits are shared consistently.

## Official updates

The update panel checks official published, non-prerelease GitHub Releases. A compatible release must include `cortex-release.zip` and `cortex-release.zip.sha256`. It never updates from the development branch or resets the source checkout. Until a compatible official release is published, installation stays disabled.

To publish: change `PROJECT_VERSION` and the changelog, create a matching `vVERSION` tag and publish an official GitHub Release. The release workflow builds the UI, validates dependencies and attaches the checksummed bundle. Publishing remains a maintainer action; local development does not publish anything. A bundle can be built locally with `python scripts/build_release.py` after the WebUI build.

Updates prepare code, compiled UI and a separate Python environment under `.cortex/releases/`. The stable `start.py` launcher checks readiness with a per-launch identifier before reporting success. Startup failure returns to the previous release. Restore points select the matching code/UI/Python environment; the initial source version also keeps a source snapshot. Configuration and credentials remain outside the release directories and are not rolled back. The source snapshot reuses the original Python environment, which the updater never modifies.

Run the service through `python start.py` for supervised restarts and automatic startup rollback. Direct `uvicorn main.api.app:app` is useful for development but does not provide the same parent-process supervision. Use a single application worker for this local-file state and update manager. If deploying a multi-instance service, disable built-in updates and manage immutable releases through your deployment system.

## Checks

```bash
npm run build --prefix webui
python -m unittest discover -s tests -v
```

The checks use temporary state and mocked upstream responses. The CI matrix covers Windows, macOS and Linux; local execution alone does not claim all three systems were run. For UI changes, verify the relevant desktop/mobile screen and the affected interaction rather than adding exhaustive UI suites.

## Restart animation

Only explicit service restarts (including the restart stage of update/restore) trigger the full white restart screen. It uses the repository logo shell; the dot fades out and the shell thins while rotating. `webui/src/app/loading.ts` defines the 600 ms motion base, 1,200 ms minimum presentation, 1,400 ms rotation and easing curve. Ordinary routes, filters and requests do not trigger it. Successful reconnection checks the launcher identity before returning the logo. Reduced-motion users receive a short static transition.


## Extension architecture and unified configuration

`main/config/schema.py` owns typed defaults, environment mappings, grouping,
sensitive flags and restart requirements. `main/config/environment.py` loads the
optional project environment file and names launcher-only variables.
`main/config/__init__.py` reads saved values with a file-signature cache,
validates settings and writes atomically.
Environment variables override saved settings. Management updates are partial;
blank secret inputs preserve the saved value and explicit clear controls remove it.

All WebUI-specific Python code is in `webui/backend`. `main/webui_bridge.py` is
the only core adapter; the generic extension loader has no WebUI route knowledge.
Business APIs and the extension share the same parser instances through
`ApplicationServices`. Removing the extension and bridge disables authentication,
key management and usage logging while preserving business APIs and layouts.

The editor measures outlined SVG paths for selection boxes and validates saved
positions against the same preview geometry. Dragging uses the SVG screen matrix,
optional edge/center snapping and boundary constraints; existing out-of-bounds
layouts remain unchanged until explicitly edited or saved. Browser preferences
control snapping and motion. Tutorial steps only explain controls and never
create keys or save layouts.

Page transitions use direction-aware opacity, translation and blur. Navigation
indicators stretch toward the next selection and settle in place. Spotlight
geometry, tutorial cards and copy transition between steps. Reduced-motion
preferences bypass these effects. Brand SVGs contain paths rather than live text,
and no white correction polygons are used.

See [deployment guide](DEPLOYMENT.md) for the CPU/GPU matrix, optional resvg, container bootstrap,
and full/core bundle commands. Docker and unavailable physical GPU combinations
must not be reported as tested solely because a local build passes.


### Settings autosave

Settings save changed fields automatically after a 700 ms idle period. Edits
made during an active request remain queued; failures retain changes and expose
a retry action. Leaving the page waits for pending saves. Sensitive credential
replacement still requires an explicit value; the administrator password keeps
its separate update action. Layout saving/applying remains explicit.

Restart requirements are compared with the extension's startup configuration.
The first pending change prompts for Restart or Restart later; the footer always
provides a restart entry. Reverting configuration to the startup values clears
pending restart state. The restart backdrop fades in/out, and navigation text
hover states use reversible opacity/color transitions.

The font selector uses HeroUI ComboBox search. Analytics uses the page's vertical
scroll when its charts exceed the viewport, avoiding clipped lower panels.

See [RELEASES.md](RELEASES.md) for the automated official release process.
