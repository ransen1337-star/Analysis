# Changelog

All notable changes to Cortex are documented in this file.

## 1.2.2

### 简体中文

发布日期：2026-12-01

#### 修复

- 修复系统级 pip 镜像配置覆盖应用所选依赖源，导致证书校验失败、无法安装更新的问题。
- pip 安装现在只使用设置中选定的 HTTPS 软件源，并优先使用 Python 证书包；失败提示区分证书错误和缺少依赖版本，且明确说明当前版本不会被替换。
- 手动检查正式版本时绕过短时缓存；版本已是最新时明确显示状态，避免误认为更新按钮失效。
- 左侧栏仅保留红色 GitHub 与停止服务图标，更新进度简化为当前阶段和进度条。

### English

Release date: 2026-12-01

#### Fixed

- Fixed system-level pip mirror settings overriding the dependency source selected in Cortex and causing TLS failures during updates.
- pip installation now uses only the HTTPS index selected in Settings and prefers Python's CA bundle. Errors distinguish certificate failures from unavailable locked packages and confirm that the active release remains untouched.
- Manual release checks now bypass the short cache; an up-to-date installation is labeled clearly instead of appearing to have a broken update button.
- Simplified the sidebar to red GitHub and stop-service icons, and reduced update progress to the active stage and progress bar.

## 1.2.1

### 简体中文

发布日期：2026-12-01

#### 新增与改进

- 更新页调整为清晰的版本操作与还原点双栏区，下方集中展示当前版本更新日志；小屏幕下自动切换为单列。
- 设置页放开内容宽度，并将表单按屏幕宽度排成三列或两列；桌面常用分类可在首屏查看。
- 更新日志随网站语言切换为简体中文或 English，避免同一页面混排两种语言。
- 每周及手动构建 Linux、macOS、Windows 多平台 Python 3.12/3.13 离线依赖包，并按锁文件哈希发布依赖镜像。
- 更新前比较当前环境与依赖锁文件；无变化时跳过环境创建和安装，有变化时仅安装新增或版本变化的锁定依赖。
- 更新时可选择 GitHub 离线依赖包或 HTTPS pip 软件源；安装前校验平台、Python 版本、锁文件、压缩包及 wheel 哈希。
- 更新过程显示阶段进度和下载进度，并加入视差品牌动画；新服务确认启动后结束动画并刷新页面。
- 左侧栏增加 GitHub 项目链接与需要确认的停止服务入口。

#### 修复

- 修复 Windows 发布包和恢复快照的文件清单路径格式，确保跨平台完整性校验正常。
- 修复多版本环境中重复依赖元数据可能导致版本判断错误的问题。
- 补齐依赖源、完整性校验、平台匹配和启动失败的中文提示。
- 未设置自定义证书时使用当前 Python 的证书包，减少依赖安装时的 TLS 证书错误。

### English

Release date: 2026-12-01

#### Added and improved

- Reworked the update page into a clear two-column area for release actions and restore points, with the current release notes below; narrow screens switch to a single column.
- Reclaimed settings page width and arranged fields in two or three columns by screen size, keeping common desktop categories visible without scrolling.
- Release notes now follow the website language and display in Simplified Chinese or English without mixing both languages.
- Added weekly and manual builds of offline Python 3.12/3.13 dependency packages for Linux, macOS, and Windows, published against the dependency lock hash.
- The updater compares the active environment with the dependency lock first. It skips environment creation and installation when nothing changed, and installs only missing or changed locked packages otherwise.
- Added a choice of GitHub wheelhouse packages or an HTTPS pip index. Packages are checked against the platform, Python version, lock hash, archive digest, and wheel hashes before installation.
- Added phase and download progress with parallax brand motion; the page completes its transition and reloads after confirming the new service has started.
- Added a GitHub project link and a confirmation-protected stop-service action to the sidebar.

#### Fixed

- Normalized release and restore manifest paths so integrity checks work across operating systems.
- Fixed dependency version detection when multiple release environments expose duplicate package metadata.
- Added clear errors for dependency sources, integrity checks, platform mismatches, and startup failures.
- Reuse the active Python certificate bundle when no custom certificate is configured, reducing TLS errors during dependency installation.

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
