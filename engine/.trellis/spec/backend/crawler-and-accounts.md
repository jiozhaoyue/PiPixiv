# 采集适配器、账号池与网络实测规范

## 1. 适配器边界与复用
- 核心层仅识别 `SourceSpec`、`PostDTO` 与 `PlatformAdapter` Protocol。
- 任务执行器（`JobRunner` / CLI）必须经平台注册表按 `source_platform` 动态查找适配器，严禁硬编码单一平台实现。
- 适配器按需混合复用成熟开源库（如 `gallery-dl`、`gppt`）与受控 `httpx` 实现，同时保留账号池路由与风控拦截。

## 2. 账号池与 OAuth 实测纪律
- 公共目标（标签搜索/榜单）按健康分动态路由；私有目标（关注/收藏/FANBOX 订阅）强绑定 `account_id`。
- **全局串行刷新**：并发 worker 遇 401 时挂起并等待全局锁内单次刷新，校验 `token_generation` 防重复刷新，新 `refresh_token` 原子写回数据库后唤醒重试。
- **OAuth 凭证实测铁律**：
  - `X-Client-Time` 为 UTC ISO-8601，`X-Client-Hash = md5(X-Client-Time + hash_secret)`（固定盐常量，非 `client_secret` 的 md5）。
  - 刷新 token **必须使用主 `client_id` / `client_secret`** 并携带 `get_secure_url=1`；已实测报错的独立 refresh 凭证对已从 `defaults.toml` 与 `oauth.py` 彻底移除。

## 3. 网络与风控
- 中国大陆环境下 `app-api.pixiv.net` 存在 DNS 污染与 TLS SNI 阻断双重封锁，改 hosts 无效，必须走代理或合规反代；分流规则须让 `pixiv.net` 与 `pximg.net` 走代理节点。
- 下载并发必须由 `asyncio.Semaphore` 严格消费 `download_workers` 配置，结合风控三档（`conservative`/`standard`/`aggressive`）、间隔抖动、活跃时段曲线与熔断器。
- `pximg` 下载必须带 `Referer` 头；服务端反代统一改写为同源 `/pximg/`。
