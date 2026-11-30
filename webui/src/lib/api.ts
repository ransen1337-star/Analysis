let csrf = "";
let errorLanguage = "zh";
export function setCsrf(value: string) {
  csrf = value;
}
export function setErrorLanguage(value: string) {
  errorLanguage = value;
}
const errorTranslations: Record<string, string> = {
  "Failed to fetch": "无法连接服务，请检查服务状态和网络连接。",
  "The selected system font is unavailable": "所选字体不可用，请重新选择字体。",
  "The default layout is read-only; create a copy": "默认布局为只读，请先复制后再编辑。",
  "Up to 50 layouts are allowed per platform": "每个平台最多保存 50 个布局。",
  "Layout not found": "找不到该布局，请刷新后重试。",
  "The default layout cannot be deleted": "默认布局不能删除。",
  "Apply another layout before deleting this one": "请先应用其他布局，再删除当前布局。",
  "Updates are managed by the deployment environment": "更新由当前部署环境管理。",
  "Restore is managed by the deployment environment": "恢复操作由当前部署环境管理。",
  "Restore point was not found": "找不到该恢复点，请刷新后重试。",
  "No installable official release is available": "目前没有可安装的正式版本。",
  "Release checksum mismatch": "安装包校验失败，请重新检查更新。",
  "Release version mismatch": "安装包版本不匹配，请重新检查更新。",
  "The selected release environment is missing": "找不到所选版本的运行环境。",
  "Raw markup is not accepted": "不支持原始标记内容。",
  "Raw SVG is not accepted": "不支持直接提交 SVG。",
  "Card document exceeds 100 KB": "卡片内容过大，请减少文字或标签。",
  "Card text is too long": "卡片文字过长，请缩短后重试。",
  "Image exceeds 8 MiB": "图片不能超过 8 MiB。",
  "Image dimensions are too large": "图片尺寸过大，请更换图片。",
  "Image host is not allowed": "图片来源不受支持，请使用受支持平台的图片。",
  "Image destination is not public": "无法访问该图片地址。",
  "Only raster images are accepted": "仅支持常见位图格式。",
  "Too many image redirects": "图片跳转次数过多，无法加载。",
  "This instance accepts local connections only": "当前服务仅允许本机连接。",
  "Invalid credentials": "账号或密码错误。",
  "Not authenticated": "登录状态已失效，请重新登录。",
  "Forbidden": "没有权限执行此操作。",
  "Only bilibili.com and b23.tv links are supported": "仅支持 Bilibili 视频链接。",
  "Only douyin.com, iesdouyin.com, and v.douyin.com video links are supported": "仅支持抖音视频链接。",
  "Only public github.com repository links are supported": "仅支持公开的 GitHub 仓库链接。",
  "Unable to extract the Douyin video id from this link": "无法从该链接识别抖音视频，请检查链接是否正确。",
  "Unable to load this Douyin page right now": "暂时无法读取抖音页面，请稍后重试。",
  "Unable to extract data from this Douyin page right now": "暂时无法解析抖音页面，请稍后重试。",
  "Unable to decode data from this Douyin page right now": "无法读取抖音页面数据，请稍后重试。",
  "Unable to find the Douyin video payload right now": "未能在抖音页面中找到视频信息。",
  "This Douyin video is unavailable or cannot be accessed from the public share page": "该抖音视频不可用，或无法通过公开分享页访问。",
  "Unable to build the video source for this Douyin link right now": "暂时无法获取该抖音视频，请稍后重试。",
  "Unable to parse this Bilibili link right now": "暂时无法解析该 Bilibili 链接，请稍后重试。",
  "Unable to load this Bilibili page right now": "暂时无法读取 Bilibili 页面，请稍后重试。",
  "Unable to extract data from this Bilibili page right now": "暂时无法解析 Bilibili 页面，请稍后重试。",
  "Unable to decode data from this Bilibili page right now": "无法读取 Bilibili 页面数据，请稍后重试。",
  "Unable to build the video source for this Bilibili link right now": "暂时无法获取该 Bilibili 视频，请稍后重试。",
  "GitHub API rate limit reached. Configure GITHUB_TOKEN or use the official card style.": "GitHub API 请求次数已达上限，请配置 GITHUB_TOKEN 或使用官方卡片样式。",
  "Unable to load GitHub repository metadata right now": "暂时无法读取 GitHub 仓库信息，请稍后重试。",
  "Unable to load GitHub API rate limit right now": "暂时无法读取 GitHub API 配额，请稍后重试。",
  "GitHub returned an invalid repository response": "GitHub 返回了无效的仓库信息。",
  "Only public repositories are supported": "仅支持公开仓库。",
  "Hardware rasterization is unavailable; select CPU or Auto": "当前无法使用 GPU 渲染，请选择 CPU 或自动模式。",
  "GPU execution requires Chromium": "GPU 执行需要使用 Chromium 渲染器。",
  "Renderer is busy; retry shortly": "渲染任务繁忙，请稍后重试。",
  "This blur effect requires resvg or Chromium": "此模糊效果需要 resvg 或 Chromium 渲染器。",
  "resvg was not found; install it or select another renderer": "未找到 resvg，请安装后重试，或选择其他渲染器。",
  "Cairo is unavailable; choose Chromium or install Cairo": "未检测到 Cairo，请安装 Cairo 或选择 Chromium。",
  "Unable to render share card image": "卡片渲染失败，请检查设置后重试。",
  "No compatible browser was found for share-card rendering": "未找到可用于卡片渲染的浏览器，请检查 Chromium 设置。",
  "Only svg and png share-card modes are supported": "卡片格式仅支持 SVG 或 PNG。",
  "Only performance, balanced, and quality PNG presets are supported": "图片质量选项无效，请重新选择。",
  "Only svg, png, and jpg share-card formats are supported": "卡片格式仅支持 SVG、PNG 或 JPG。",
  "Image URLs must use the supported platform image domains": "图片地址必须来自受支持的平台域名。",
  "Too many or overly long tags": "标签数量过多或内容过长，请精简后重试。",
  "Incorrect administrator password": "管理员密码错误。",
  "Unable to load GitHub budget": "暂时无法读取 GitHub 配额，请稍后重试。",
  "Only Bilibili, Douyin and GitHub links are supported": "仅支持 Bilibili、抖音和 GitHub 链接。",
  "Unable to parse this link": "无法解析该链接，请检查链接后重试。",
  "Unable to load the official GitHub preview": "暂时无法加载 GitHub 官方预览图。",
  "Invalid layout ID": "布局标识无效，请刷新后重试。",
  "Create an administrator password before enabling remote access": "启用远程访问前，请先设置管理员密码。",
  "API key not found": "找不到该 API 密钥，请刷新后重试。",
  "Choose a valid date range within thirty days": "请选择 30 天内的有效日期范围。",
  "Unable to check official releases": "暂时无法检查正式版本，请稍后重试。",
  "Restore requires explicit confirmation": "请确认后再恢复此版本。",
  "Not found": "找不到请求的内容，请刷新后重试。",
  "Asset not found": "找不到该资源，请重新加载。",
  "Too many requests; retry in one minute": "请求过于频繁，请一分钟后重试。",
  "Request origin is not allowed": "请求来源不受允许。",
  "Cross-site request is not allowed": "已拦截跨站请求，请刷新页面后重试。",
  "Session verification failed; sign in again": "登录状态验证失败，请重新登录。",
  "External API is disabled; only direct local requests are allowed": "外部 API 尚未启用，目前仅允许本机直接访问。",
  "An API key is required": "此操作需要 API 密钥。",
  "This API key is disabled": "此 API 密钥已停用。",
  "This API key cannot access this platform": "此 API 密钥无权访问该平台。",
  "API key request limit reached": "API 密钥已达到请求频率上限，请稍后重试。",
  "API concurrency limit reached": "API 并发数已达到上限，请稍后重试。",
  "This instance accepts private network connections only": "当前服务仅允许本地或局域网连接。",
  "Configure the trusted reverse proxy address": "请配置可信反向代理地址。",
  "Public access requires HTTPS through a trusted proxy": "公网访问必须通过可信代理使用 HTTPS。",
  "Host is not allowed in local mode": "本机模式下不允许此访问地址。",
  "Request exceeds 256 KB": "请求内容超过 256 KB。",
  "Administrator sign-in required": "请先登录管理员账号。",
  "Sign-in required to view API documentation": "登录后才能查看 API 文档。",
  "Administrator access required": "此操作需要管理员权限。",
  "Password must contain at least 12 characters": "密码至少需要 12 个字符。",
  "Build the WebUI: npm ci --prefix webui && npm run build --prefix webui": "WebUI 尚未构建，请先完成前端构建。",
  "Local mode requires a loopback listen address": "本机模式需要使用本机监听地址。",
  "Public mode requires an HTTPS public URL and trusted proxy": "公网模式需要 HTTPS 公开地址和可信代理。",
  "Proxy URL must use http, https or socks5 and include a host": "代理地址须使用 HTTP、HTTPS 或 SOCKS5，并填写主机名。",
  "GPU testing requires Chromium": "GPU 压测需要选择 Chromium 渲染器。",
  "LAN and public modes require a non-loopback listen address": "局域网或公网模式需要监听非回环地址，例如 0.0.0.0。",
  "Public URL must contain only an HTTP(S) origin": "公开地址仅填写 HTTP(S) 协议、域名和端口，不包含路径或查询参数。",
  "Public mode requires an administrator password": "启用公网模式前，请先设置管理员密码。",
  "Invalid client address": "客户端地址无效。",
  "Unable to install release dependencies. Check the package index, TLS certificates and network.": "依赖安装失败，请检查软件源、TLS 证书和网络连接。更新未应用，当前版本仍可继续使用。",
  "Release file integrity check failed": "版本文件完整性校验失败，请重新下载更新。",
  "Release file checksum manifest is missing": "版本缺少文件校验清单，请重新下载完整更新包。",
  "pip source must be an HTTPS URL without credentials": "pip 软件源须使用 HTTPS 地址，且不包含账号、密码、查询参数或片段。",
  "No dependency package is available for this platform; select pip": "当前平台尚无依赖包，请选择 pip 软件源。",
  "Dependency package is not published yet; select pip or run the dependency action": "该版本的依赖包尚未发布，请选择 pip 软件源，或先运行依赖构建 Action。",
  "Dependency package does not match this release or Python; select pip": "依赖包与当前版本或 Python 不匹配，请选择 pip 软件源。",
  "Dependency package integrity check failed": "依赖包完整性校验失败，请重新下载，或选择 pip 软件源。",
  "Release requirements must use exact package versions": "版本依赖清单格式无效，需要固定每项依赖版本。",
  "Release environment could not launch; restored previous release": "新版本运行环境无法启动，已恢复上一个版本。",
  "New release did not start; restored previous release": "新版本启动失败，已恢复上一个版本。",
  "Release asset is not from the official repository": "下载地址不属于官方仓库，更新已停止。",
  "Release asset is too large": "更新文件超过大小限制，更新已停止。",
  "Unsafe release archive": "更新包包含无效路径，更新已停止。",
  "Unsupported or incomplete release bundle": "更新包不完整或格式不受支持，请重新下载。",
  "Incomplete release bundle": "更新包缺少必要文件，请重新下载。",
  "GPU execution requires the Chromium renderer": "GPU 执行需要使用 Chromium 渲染器。",
};
const errorFieldNames: Record<string, string> = {
  host: "监听地址", port: "端口", public_url: "公开地址", access_mode: "访问模式",
  trusted_proxies: "可信代理", http_proxy: "HTTP 代理", https_proxy: "HTTPS 代理",
  github_token: "GitHub Token", renderer: "渲染后端", device: "执行设备",
  font_family: "卡片字体", max_concurrency: "渲染并发", request_timeout: "请求超时",
  password: "密码", name: "名称", url: "链接", requests: "请求次数", workers: "并发数",
  render_timeout: "渲染超时", render_queue_timeout: "排队超时", requests_per_minute: "每分钟请求数",
};
export function localizeError(text: string) {
  if (errorLanguage !== "zh") return text;
  if (/[\u3400-\u9fff]/u.test(text)) return text;
  if (errorTranslations[text]) return errorTranslations[text];
  if (text.startsWith("HTTP ")) return `请求失败（${text.slice(5)}），请稍后重试。`;
  const valueError = text.replace(/^Value error, /, "");
  if (errorTranslations[valueError]) return errorTranslations[valueError];
  const validation = text.match(/^(.*?): (Field required|Input should be a valid integer|Input should be a valid string)$/);
  if (validation) {
    const reason = validation[2] === "Field required" ? "此项为必填项" : validation[2] === "Input should be a valid integer" ? "请输入有效整数" : "请输入有效文本";
    const field = validation[1].split(".").at(-1) || validation[1];
    return `${errorFieldNames[field] || "设置项"}：${reason}。`;
  }
  if (text === "NetworkError when attempting to fetch resource.") return errorTranslations["Failed to fetch"];
  if (text.startsWith("Elements outside canvas:")) return "部分元素超出画布，请移入画布或关闭边界限制后保存。";
  if (text.startsWith("Unknown configuration fields:")) return "部分设置不受当前版本支持，请刷新页面后重试。";
  if (/does not appear to be an IPv[46]|not a valid (netmask|IP)|has host bits set/.test(text)) return "监听地址或可信代理格式无效，请填写有效 IP 地址或 CIDR 网段。";
  return "操作未能完成，请检查输入或连接后重试。";
}
export async function call(path: string, options: RequestInit = {}) {
  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        ...options.headers,
      },
    });
  } catch (error) {
    throw new Error(localizeError((error as Error).message));
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const detail = data.detail;
    const raw = typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? detail.map((item: any) => {
            const field = item.loc?.at(-1);
            const msg = String(item.msg || "");
            const reason = item.type === "missing" ? "此项为必填项"
              : item.type === "int_parsing" || item.type === "int_type" ? "请输入有效整数"
              : item.type === "greater_than_equal" ? `请输入不小于 ${item.ctx?.ge} 的数值`
              : item.type === "less_than_equal" ? `请输入不大于 ${item.ctx?.le} 的数值`
              : item.type === "string_too_short" ? `至少输入 ${item.ctx?.min_length} 个字符`
              : item.type === "string_too_long" ? `最多输入 ${item.ctx?.max_length} 个字符`
              : item.type === "literal_error" ? "请选择有效选项"
              : item.type === "bool_parsing" ? "请选择开启或关闭"
              : item.type === "string_type" ? "请输入有效文本"
              : localizeError(msg);
            if (errorLanguage !== "zh") return `${item.loc?.slice(1).join(".")}: ${item.msg}`;
            return `${errorFieldNames[field] || "设置项"}：${reason}`;
          }).join("\n")
        : `HTTP ${response.status}`;
    throw new Error(localizeError(raw));
  }
  return response;
}
export async function api(
  path: string,
  body?: unknown,
  method = "POST",
  signal?: AbortSignal,
) {
  return (
    await call(
      "/api/v1/console" + path,
      body === undefined
        ? { signal }
        : { method, body: JSON.stringify(body), signal },
    )
  ).json();
}
export async function render(
  document: CardDocument,
  mode = "svg",
  preset = "balanced",
  signal?: AbortSignal,
) {
  return (
    await call("/api/v1/console/cards/render", {
      method: "POST",
      body: JSON.stringify({ document, mode, preset }),
      signal,
    })
  ).blob();
}
export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export type CardDocument = {
  version: 1;
  platform?: "bilibili" | "douyin" | "github" | "custom";
  data: any;
  style: {
    layout: string;
    font_id: string | null;
    title_size: number;
    author_size: number;
    font_weight: number;
    text_color: string;
    background: string;
    accent: string;
    transparent: boolean;
    radius: number;
    inset: number;
    cover_fit: string;
    cover_position?: string;
    image_blur?: number;
    image_opacity?: number;
    fade_start?: number;
    fade_strength?: number;
    fade_direction?: string;
    cover_radius?: number;
    sheen_opacity?: number;
    cover_x?: number | null;
    cover_y?: number | null;
    cover_width?: number | null;
    cover_height?: number | null;
  };
};
export const blankDocument = (): CardDocument => ({
  version: 1,
  platform: "custom",
  data: {
    title: "Cortex",
    canonical_url: "",
    cover_url: null,
    cover_layout: "landscape",
    author: { name: "Cortex" },
    tags: [],
    primary_metrics: [],
    secondary_metrics: [],
    branding: null,
    sidebar: null,
  },
  style: {
    layout: "landscape",
    font_id: null,
    title_size: 40,
    author_size: 34,
    font_weight: 700,
    text_color: "#111827",
    background: "#FFFFFF",
    accent: "#00A1D6",
    transparent: false,
    radius: 32,
    inset: 0,
    cover_fit: "cover",
  },
});
