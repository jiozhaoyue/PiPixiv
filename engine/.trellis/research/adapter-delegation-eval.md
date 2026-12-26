# 采集器外部库委托评估（`gallery-dl` / `pixivpy` / `pixivpy-async`）

## 评估对象与实测事实（2026-12）

| 候选库 | 仓库与维护状态 | Star 规模 | HTTP/并发模型 | 关键覆盖与局限 |
|---|---|---|---|---|
| `upbit/pixivpy`（PyPI: `pixivpy3`） | GitHub 稳定低频维护，最新 `3.7.5`（2024-03） | ~2.1k | 同步 `requests` | 阻塞事件循环，不适配 FastAPI 异步 `/upstream/pixiv/*` 透传代理与 `asyncio.Semaphore` 并发；无内置异步 `refresh_hook` 回写契约。 |
| `Mikubill/pixivpy-async`（PyPI: `pixivpy-async`） | GitHub 社区维护，最新 `1.2.14` | ~162 | 异步 `httpx` | Star 规模低、生态活跃度有限，不足以替代核心层长期维护。 |
| `mikf/gallery-dl` | 2026-04 因 DMCA 从 GitHub 迁至 Codeberg（`codeberg.org/mikf/gallery-dl`），`v1.32.23+` 持续高频发版 | 原 GitHub 21k+ | 同步 `requests` CLI / extractor | 覆盖 Pixiv、FANBOX（需 `FANBOXSESSID`/`cf_clearance`）、Sketch/BOOTH/Danbooru 等大量长尾站点；适合作为独立子进程归档后端，但不适合直接充当实时异步透传代理。 |

## 架构结论

1. **核心浏览态透传与并发 API 保留现有 `httpx` 异步 `api_app.py`**：已闭环 OAuth PKCE/刷新签名、401 串行轮换回写（含 `/upstream/pixiv/*` 与 `JobRunner`）以及 `/webview/v2/novel` 正文解析，避免阻塞 FastAPI 事件循环或引入低 star 依赖。
2. **长尾站点与 FANBOX Cloudflare 场景规划 `gallery-dl` 为 P2 可选子进程后端**：在后续 P2 里程碑中以可选外部工具方式接入（用户自装或独立可选插件），不强绑入 `engine` 核心默认依赖；本评估未自动安装任何新第三方依赖。
