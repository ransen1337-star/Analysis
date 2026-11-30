<div align="center">

<img src="../main/assets/branding/cortex-logo.svg" alt="Cortex 标志" width="420">

# Cortex

**面向 Bilibili、抖音与 GitHub 公开链接解析的 API 源码项目**

<p>
  <a href="../README.md"><strong>总览</strong></a>
  &nbsp;|&nbsp;
  <a href="README.en.md"><strong>English</strong></a>
</p>

**关键词：** `B站视频解析` · `抖音视频解析` · `GitHub 仓库解析` · `视频解析 API` · `FastAPI` · `分享卡片生成`

**当前版本：** `1.2.2`

</div>

## 简介

Cortex 是一个提供 API 与 WebUI 的 FastAPI 项目，专注于 Bilibili 与抖音公开视频解析、GitHub 仓库元数据提取与分享卡片生成。

它提供：

- Bilibili 与抖音统一返回结构
- 链接过滤、规范化与固定示例链接校验
- 作者、视频与封面等元数据提取
- 支持 `svg` 或 `png` 的分享卡片，`png` 提供 `performance`、`balanced`、`quality` 三档
- GitHub 默认使用透明背景的 `cortex` 卡片（与 Bilibili / 抖音共用同一渲染链路），`official` 直接返回 GitHub 官方 OpenGraph 预览图片
- GitHub 仓库响应包含主语言与语言列表；Cortex 卡片会在标签区展示最多 3 种语言和许可证
- HeroUI v3 中英双语 WebUI：测试台、分平台卡片编辑、设置与在线 API 文档
- 正式版本更新、独立依赖环境、还原点及启动失败自动回退
- 根目录只保留 `start.py` 的简洁 `main/` 结构

## 统一返回结构

```json
{
  "product": "Cortex",
  "platform": "bilibili | douyin",
  "input_url": "string",
  "canonical_url": "string",
  "video_id": "string",
  "title": "string",
  "description": "string | null",
  "declaration": "string | null",
  "duration_seconds": 0.0,
  "published_at": "ISO-8601 | null",
  "author": {},
  "metrics": {},
  "video_source": {},
  "cover_source": {}
}
```

## GitHub 接口

GitHub 解析接口：

```text
/api/v1/github/repository?url=https://github.com/ransen1337-star/Cortex
```

GitHub 分享卡片接口：

```text
/api/v1/github/share-card?url=https://github.com/ransen1337-star/Cortex&style=cortex&mode=png
/api/v1/github/share-card?url=https://github.com/ransen1337-star/Cortex&style=official&mode=png
/api/v1/github/rate-limit
```

`style=cortex` 默认使用与 Bilibili / 抖音一致的透明横向卡片布局，并支持 `svg` 与 `png` 输出；`style=official` 直接代理 GitHub 官方 OpenGraph 图片。

GitHub Cortex 卡片右侧社区栏展示贡献者头像、贡献者数量和语言占比；语言较多时只展示前 4 种，避免文本溢出。

## GitHub API 配额

Cortex 风格卡片会调用 GitHub REST API 获取仓库数据。GitHub 通常为未认证请求提供每 IP 每小时 60 次额度，为认证请求提供每小时 5,000 次额度。经常生成卡片时，请配置只读公开仓库权限的细粒度 Token：

```bash
export GITHUB_TOKEN=github_pat_your_token
```

`/api/v1/github/rate-limit` 会返回实际生效的总额度、剩余额度与重置时间，不会返回 Token。`official` 卡片仅代理 GitHub OpenGraph 图片，不消耗上述 REST API 配额。

## PNG 渲染

PNG 默认使用 CairoSVG，需安装系统 Cairo 库。macOS 可执行 `brew install cairo`。设置 `CORTEX_SHARE_CARD_RENDERER=chromium` 可改用 Chrome/Chromium；设置 `CORTEX_SHARE_CARD_GPU=1` 可请求 Chromium GPU 栅格化。`CORTEX_SHARE_CARD_MAX_CONCURRENCY` 控制 PNG 并发渲染数量。

## 预览

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="../main/assets/docs/readme-bilibili-card.png" alt="Bilibili 分享卡片预览" width="96%">
      <br>
      <strong>Bilibili 分享卡片</strong>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="../main/assets/docs/readme-douyin-card.png" alt="抖音分享卡片预览" width="96%">
      <br>
      <strong>抖音分享卡片</strong>
    </td>
  </tr>
</table>

<details>
  <summary><strong>Bilibili 完整 JSON 示例</strong></summary>

```json
{
  "product": "Cortex",
  "platform": "bilibili",
  "input_url": "https://www.bilibili.com/video/BV15kVJzYE5N",
  "canonical_url": "https://www.bilibili.com/video/BV15kVJzYE5N",
  "video_id": "BV15kVJzYE5N",
  "title": "《消失的青年》：面对焦虑，我们依然还有选择",
  "description": "在社交媒体上，别人的生活永远精彩，自己的生活却布满雷区。从育儿、到读书、到求职，从年龄到外貌，青年们的人生似乎正在被焦虑消除。\n \n2025年五四青年节到来之际，B站发布了短片《消失的青年》，希望大家在面对焦虑时，依然还有选择。",
  "declaration": null,
  "duration_seconds": 246.0,
  "published_at": "2025-05-04T02:00:00Z",
  "author": {
    "name": "哔哩哔哩弹幕网",
    "unique_id": "8047632",
    "sec_uid": null,
    "profile_url": "https://space.bilibili.com/8047632",
    "avatar_url": "https://i0.hdslb.com/bfs/face/0c84b9f4ad546d3f20324809d45fc439a2a8ddab.jpg",
    "signature": "哔哩哔哩 干杯  ( ゜- ゜)つロ",
    "follower_count": 4027756,
    "total_favorited": null,
    "verification": {
      "is_verified": true,
      "theme": "blue",
      "text": "bilibili机构认证 哔哩哔哩弹幕网官方账号"
    }
  },
  "metrics": {
    "play_count": 6414979,
    "danmaku_count": 321,
    "comment_count": 1412,
    "like_count": 56590,
    "share_count": 13266,
    "favorite_count": 39374,
    "coin_count": 24380
  },
  "video_source": {
    "url": "https://upos-sz-estgcos.bilivideo.com/upgcxcode/17/80/29778248017/29778248017-1-192.mp4?e=ig8euxZM2rNcNbR17zdVhwdlhWRahwdVhoNvNC8BqJIzNbfq9rVEuxTEnE8L5F6VnEsSTx0vkX8fqJeYTj_lta53NCM=&gen=playurlv3&os=estgcos&mid=0&uipk=5&trid=c79f4a3276484807b8078bb934b681dh&nbs=1&og=cos&oi=665489043&platform=html5&deadline=1781025430&upsig=543e05de07ab56a9a49ea7f9ac68d2eb&uparams=e,gen,os,mid,uipk,trid,nbs,og,oi,platform,deadline&bvc=vod&nettype=0&bw=941907&lrs=-1&buvid=&build=0&dl=0&f=h_0_0&agrr=0&orderid=0,1",
    "request_headers": {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
    },
    "source_mode": "single_file",
    "audio_url": null,
    "format_id": "html5-durl-64",
    "quality": "720P 高清",
    "container": "mp4",
    "width": 1280,
    "height": 720,
    "fps": null
  },
  "cover_source": {
    "url": "https://i1.hdslb.com/bfs/archive/d6f84751ef91dacee0aacc64e7d6f0bd35ae1b8f.jpg",
    "request_headers": {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
    }
  }
}
```
</details>

<details>
  <summary><strong>抖音完整 JSON 示例</strong></summary>

```json
{
  "product": "Cortex",
  "platform": "douyin",
  "input_url": "https://www.iesdouyin.com/share/video/7634486870264597775/",
  "canonical_url": "https://www.douyin.com/video/7634486870264597775",
  "video_id": "7634486870264597775",
  "title": "抖音首发 | Google Cloud Next 26 开幕主题演讲：智能体云 The Agentic Cloud （视频由Google Cloud授权发布）",
  "description": "抖音首发 | Google Cloud Next 26 开幕主题演讲：智能体云 The Agentic Cloud （视频由Google Cloud授权发布）\n #抖音前沿科技首发计划#Google#GoogleCloudNext#AI新星计划#前沿科技趋势发布月",
  "declaration": null,
  "duration_seconds": 5941.611,
  "published_at": "2026-04-30T09:48:24Z",
  "author": {
    "name": "抖音精选官方账号",
    "unique_id": "48751955702",
    "sec_uid": "MS4wLjABAAAApksOkI0F7EMtId8CEunyMrlPTWGpOTDuqdlZ8VmCqcQXq7p_tDdUtFB_rLV-rqez",
    "profile_url": "https://www.douyin.com/user/MS4wLjABAAAApksOkI0F7EMtId8CEunyMrlPTWGpOTDuqdlZ8VmCqcQXq7p_tDdUtFB_rLV-rqez",
    "avatar_url": "https://p11.douyinpic.com/aweme/100x100/aweme-avatar/tos-cn-avt-0015_c0e5aad3548629d5e69f3104afa86d12.jpeg?from=327834062",
    "signature": "官方邮箱：douyinjingxuan@bytedance.com\n直播回放：均在主页【节目】板块哦",
    "follower_count": 1148000,
    "total_favorited": 84058107,
    "verification": {
      "is_verified": true,
      "theme": "red",
      "text": "抖音精选官方账号"
    }
  },
  "metrics": {
    "play_count": null,
    "danmaku_count": null,
    "comment_count": 649,
    "like_count": 12000,
    "share_count": 499,
    "favorite_count": 1399,
    "coin_count": null
  },
  "video_source": {
    "url": "https://v99-coldx.douyinvod.com/9112143df5533d34c56571e294724daf/6a2853bc/video/tos/cn/tos-cn-ve-15/owhTIabfRGAcKSXiXkLfB7TXDBZAWCI5EJeCzI/?a=1128&ch=0&cr=0&dr=0&cd=0%7C0%7C0%7C0&cv=1&br=649&bt=649&cs=0&ds=3&ft=KGkhUyqfRR0syrC3-Dy2Nc0iPMgzbL8EKWRU_49fS~wSNv7TGW&mime_type=video_mp4&qs=0&rc=NzVlODw7PDtoOzVlZmlnN0BpanA4bnk5cnRsOjMzNGkzM0AwLmAyMi5hXzIxMDIuLTVhYSNhZmVzMmQ0MW1hLS1kLWFzcw%3D%3D&btag=80010e000b8001&cquery=100y&dy_q=1781018231&feature_id=f5241e7604dff1d9d6c943fd20bd51a2&l=20260609231711E0D17627A5D04E6AFB66",
    "request_headers": null,
    "source_mode": "single_file",
    "audio_url": null,
    "format_id": "douyin-play",
    "quality": "720p",
    "container": "mp4",
    "width": 1920,
    "height": 1080,
    "fps": null
  },
  "cover_source": {
    "url": "https://p11-sign.douyinpic.com/tos-cn-i-dy/ba28e7f300e0425386c18de416fd2484~tplv-dy-resize-walign-adapt-aq:540:q75.jpeg?lk3s=138a59ce&x-expires=1782226800&x-signature=vGXcIpLffj1kiXRq3jssYGQL6Uo%3D&from=327834062&s=PackSourceEnum_DOUYIN_REFLOW&se=false&sc=cover&biz_tag=aweme_video&l=2026060923171006F4A6782875E3D29F5D",
    "request_headers": null
  }
}
```
</details>

快照文件：

- [main/assets/docs/readme-bilibili-response.json](../main/assets/docs/readme-bilibili-response.json)
- [main/assets/docs/readme-douyin-response.json](../main/assets/docs/readme-douyin-response.json)

## 快速开始

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r main/requirements.lock
npm ci --prefix webui
npm run build --prefix webui
python start.py
```

默认地址：

```text
http://127.0.0.1:8000
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/openapi.json
http://127.0.0.1:8000/console/
```

## WebUI

`/console/` 提供测试台、编辑台、设置和在线 API 文档。支持中英双语、明暗主题，以及可配置的本机、局域网和公网访问。默认仅本机免登录；远程模式需先创建管理员密码。编辑台按 Bilibili、抖音、GitHub 分别管理服务端布局方案：默认方案只读，复制后可拖动元素或输入坐标，并调整封面模糊和渐隐；保存并应用后，该平台所有出图请求立即使用所选方案，内容仍由每次请求提供。

控制台可将 GitHub 凭据、渲染设置和 HTTP/HTTPS 代理保存到 `.cortex/config.json`。该文件被 Git 忽略，敏感值不会返回到浏览器；保存后重启服务即可生效。

更新仅安装带有兼容版本包的正式 Release，更新日志与版本操作并排展示。代码、前端与独立 Python 环境验证后一起切换；启动失败自动回退，源码工作区不会被重置。完整开发与部署说明见 [DEVELOPMENT.md](DEVELOPMENT.md)。

## 示例接口

```text
/api/v1/bilibili/video-analysis?url=https://www.bilibili.com/video/BV15kVJzYE5N/
/api/v1/douyin/video-analysis?url=https://www.iesdouyin.com/share/video/7634486870264597775/
/api/v1/bilibili/share-card?url=https://www.bilibili.com/video/BV15kVJzYE5N/
/api/v1/bilibili/share-card?url=https://www.bilibili.com/video/BV15kVJzYE5N/&mode=svg
/api/v1/douyin/share-card?url=https://www.iesdouyin.com/share/video/7634486870264597775/&mode=png&preset=performance
/api/v1/douyin/share-card?url=https://www.iesdouyin.com/share/video/7634486870264597775/&mode=png&preset=quality
```

## 项目结构

```text
.env.example                 环境变量参考
.env                         本机私有覆盖配置（Git 忽略）
main/config/                 类型化默认值、.env 加载、校验与存储
main/api/                    公开 API 与应用组合
main/core/                   运行时、缓存、字体、布局和更新监督
main/services/               平台解析、卡片模型、渲染和资源获取
main/assets/                 共享品牌、字体与 API 文档资源
main/webui_bridge.py         可选 WebUI 扩展接入器
webui/backend/               控制台路由、访问控制和使用记录
webui/src/                   React 页面、组件、动画和样式
scripts/                     构建、打包和冒烟检查工具
deploy/                      Docker 与各平台部署示例
tests/                       精简的后端和打包验证
start.py                     受监督的启动入口
```

配置定义和环境变量名称统一放在 `main/config/`。启动器会加载可选的 `.env`；
Shell 环境变量优先于文件。持久化配置、凭据和运行状态仍保存在 `.cortex/`。

WebUI 的更新检查使用官方正式 Release；开发分支不会成为安装来源。

## 说明

> #### <img src="../main/assets/branding/callout-important.svg" alt="" width="18" align="absmiddle"> 重要
>
> - 仓库内示例链接固定为 `https://www.bilibili.com/video/BV15kVJzYE5N/`
> - 仓库内示例链接固定为 `https://www.iesdouyin.com/share/video/7634486870264597775/`
> - 分享卡片接口同时支持原始 `svg` 和渲染后的 `png`
> - PNG 预设提供 `performance`、`balanced`、`quality` 三档
> - 抖音公开分享页可能无法稳定拿到真实播放量

## 其他文档

- 总览: [README.md](../README.md)
- English: [README.en.md](README.en.md)
- [发布说明](RELEASES.md)

## 协议

Cortex 采用 `PolyForm Noncommercial 1.0.0` 源码开放协议。

- [LICENSE](../LICENSE)
- [LICENSE.zh-CN.md](LICENSE.zh-CN.md)
- [NOTICE](../NOTICE)
- [TRADEMARKS.md](../TRADEMARKS.md)

---

❤️‍🩹感谢您使用 Cortex，Built with ❤️ by Ransen1337-star

## 架构与部署

WebUI 现在是可选扩展，页面和专用后端位于 `webui/`，通过 `main/webui_bridge.py` 接入。环境配置统一定义在 `main/config/`。移除扩展与接入文件后，核心 API 无需登录或密钥。详见 [部署与性能说明](DEPLOYMENT.md)。
