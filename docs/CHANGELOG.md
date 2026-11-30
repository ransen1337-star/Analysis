# Changelog

All notable changes to Cortex are documented in this file.

## Unreleased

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
