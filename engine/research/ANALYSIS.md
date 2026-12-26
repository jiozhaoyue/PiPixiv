# Pixiv 生态 GitHub 仓库分析报告

> 数据来源：`research/raw/`（100 组关键词扫描）、`research/deep/`（47 个仓库深挖）、`research/registry.md`（2420 仓库总登记册）。
> 生成：2026-11-15。工具链：`research/tools/`（scan / fetch / merge，配置在 `research/config.json`，关键词在 `keywords.tsv`，目标在 `targets.txt`）。

## 1. 扫描覆盖度

- 100 组关键词（pixiv 主词按星数取前 1000 + downloader/crawler/client/oauth/pximg/fanbox/booth/sketch/ugoira/kikoeru/muzei/rss/bot 变体 + 5 个 topic 通道 + 批次 7 盲区：日文「ピクシブ」、小说/漫画/翻译专项、userscript/tampermonkey/油猴、booth.pm、nonebot、saucenao、离线本地库、sdk、dart/rust 侧、mcp）。
- 相关性过滤后收录 **2420** 个仓库。
- 机器分类：downloader 751 / other 885 / proxy 247 / client 205 / bot 103 / api-lib 93 / extension 68 / rss 34 / wallpaper 34。
- 已知遗漏风险：纯 README 内提及 pixiv 的仓库（GitHub 搜索只覆盖 name/description/topics）；已用 topic 通道与 awesome 类清单补漏。

## 1.1 批次 7 新增结论（2026-11-15 追加）

| 发现 | 价值 |
|------|------|
| [eggplants/get-pixivpy-token (gppt)](https://github.com/eggplants/get-pixivpy-token) 199★ | **重授权流程核心依赖候选**：v5 重写为 `gppt login/configure`，支持 2FA（totp_secret/otpauth URI/1Password op:// 链接）、profile 多账号 token 文件（`~/.config/gppt/<profile>.token.json`）。直接映射 FR-A4 |
| [Mikubill/pixivpy-async](https://github.com/Mikubill/pixivpy-async) 162★ | 纯异步 Pixiv API，**内置 `bypass=True` SNI 直连**；2023 后停更——引擎自研 httpx 适配层时作语义参考，或短期作过渡依赖 |
| 反搜生态：[Decimation/SmartImage](https://github.com/Decimation/SmartImage) 1381★、[kitUIN/PicImageSearch](https://github.com/kitUIN/PicImageSearch) 738★（聚合 SauceNAO/IQDB/Ascii2D/trace.moe）、[mixmoe/HikariSearch](https://github.com/mixmoe/HikariSearch) 142★ | v2 WORKFLOW-V3 的反搜级联（本地缓存→SauceNAO→Ascii2D）依赖层，Phase 4 偏好模块的反搜功能直接可用 PicImageSearch |
| [flexbooru/flexbooru](https://github.com/flexbooru/flexbooru) 914★ | booru 系 Android 客户端成熟先例（Danbooru/Moebooru/Gelbooru），Phase 4 第二平台 UI 参考 |
| [bot-ssttkkl/nonebot-plugin-pixivbot](https://github.com/bot-ssttkkl/nonebot-plugin-pixivbot) 137★ | 订阅推送/随机插画/画师更新推送的 bot 语义（此前 ssttkkl/PixivBot 只是 Docker 壳，已 archive） |
| PixivFE | 主仓在 **Codeberg（PixivFE/PixivFE）**，GitHub 仅镜像 fork；隐私前端/反代参考 |
| pxder 原版 | **已消失**（仅存 MeowCold/Miao-Pxder 死仓与 zz1998022/pxder-zig 重写版）；经典工具维护风险实证 |
| SaferPixivFanboxDownloader | **已消失**（搜索无果），fanbox 下载需求收敛到 xuejianxianzun/PixivFanboxDownloader 与 PixivUtil2 |
| [zz1998022/pxder-zig](https://github.com/zz1998022/pxder-zig) | Zig 单二进制跨平台重写，小型化分发思路参考 |
| [Kyy008/PixivFetcher](https://github.com/Kyy008/PixivFetcher) | GUI 抓取下载（pid/画师/收藏/关注+标签日期筛选），个人工具形态参考 |
| [shitianyaa/pixiv-toolbox](https://github.com/shitianyaa/pixiv-toolbox) | Flask + Playwright + pixivpy-async 的 Web 可视化一站式工具，webui 反面/正面素材 |
| [asadahimeka/PixivCollection](https://github.com/asadahimeka/PixivCollection) | 本地收藏夹管理（爬取/下载/转换/阅览/统计）——与引擎「绝版归档+本地库」语义相近 |

## 2. 高价值仓库（按用途分组）

### 2.1 引擎架构标杆（我们的 Python CLI 核心直接对标）

| 仓库 | 星 | 语言 | 为什么重要 |
|------|----|------|-----------|
| [mikf/gallery-dl](https://github.com/mikf/gallery-dl) | 20512 | Python | 通用图站下载器的事实标准。**extractor 插件架构**、配置系统、文件名格式化模板、下载历史去重（SQLite/Postgres archive）、cookie-from-browser、ugoira 转换（FFmpeg + mkvmerge 精确帧时序）、pixiv+fanbox 双支持。已迁 Codeberg。GPL-2.0 |
| [Nandaka/PixivUtil2](https://github.com/Nandaka/PixivUtil2) | 2701 | Python | Pixiv 专用功能最全的 CLI（我们本地已有 fork）。来源矩阵最广：member/image/tags/list/书签(含私密)/关注新图/标题+说明/member 书签/group/**FANBOX 全套**/**Sketch**；batch_job.json 批处理；数据库管理（清理/导出/级联删除/黑名单）；ugoira 批量重编码；XMP 元数据写回。BSD-2 |
| [xuejianxianzun/PixivBatchDownloader](https://github.com/xuejianxianzun/PixivBatchDownloader) | 5801 | TypeScript | 功能矩阵天花板（扩展形态）。下载用户作品/收藏/关注/榜单/搜索；多维过滤；自定义目录与文件名；ugoira→WebP/WebM/GIF/APNG；小说 TXT/EPUB；头像封面；**定时爬取**；**断点续传**；下载历史去重；Android 可用（Quetta 浏览器）。GPL-3.0 |
| [txperl/PixivBiu](https://github.com/txperl/PixivBiu) | 1487 | Go | **Core + Desktop 分离**：Core 是单二进制 server（全功能 Web API + 静态前端），Desktop 是纯套壳。=「CLI/服务核心 + GUI 壳」的直接先例。Docker、环境变量配置、ugoira 格式配置。MIT |
| [y-young/nazurin](https://github.com/y-young/nazurin) | 329 | Python | **三层可插拔**：site 插件 × storage 驱动 × database 驱动，19 个站。与 v2 的 PlatformAdapter 思想互证。MIT |
| [Ljzd-PRO/KToolBox](https://github.com/Ljzd-PRO/KToolBox) | 597 | Python | Kemono/Pawchive（fanbox/fantia 镜像）下载器：CLI+库双形态、高度可配置、iOS 快捷指令。镜像站兜底通道。BSD-3 |

### 2.2 API 层

| 仓库 | 星 | 语言 | 要点 |
|------|----|------|------|
| [upbit/pixivpy](https://github.com/upbit/pixivpy) | 2056 | Python | App-API 封装标准。refresh_token OAuth（PKCE）、X-Client-Time/Hash 签名头、**ByPassSniApi 大陆直连**、pydantic 模型。v2 已在用。Unlicense |
| [akameco/pixiv-app-api](https://github.com/akameco/pixiv-app-api) | 225 | TS | Node 侧参考，2023 后停更。MIT |
| [pixiv/charcoal](https://github.com/pixiv/charcoal) | 378 | TS | **pixiv 官方设计 tokens**，做 GUI 时可白嫖设计语言。 |

### 2.3 FANBOX / BOOTH / Sketch / ASMR 专项

| 仓库 | 星 | 语言 | 要点 |
|------|----|------|------|
| [xuejianxianzun/PixivFanboxDownloader](https://github.com/xuejianxianzun/PixivFanboxDownloader) | 1121 | TypeScript | fanbox 批量下载扩展：类型过滤、自定义文件名、付费内容需已购。GPL-3 |
| [hareku/fanbox-dl](https://github.com/hareku/fanbox-dl) | 269 | Go | fanbox CLI：supporting/following/creator 三来源、dir-by-plan/dir-by-post、dry-run、skip-images/files、FANBOXSESSID。MIT |
| [vscodev/neokikoeru](https://github.com/vscodev/neokikoeru) | 648 | Go/Vue | DLsite ASMR 流媒体服务器（WebDAV/OneDrive 挂载） |
| [Number178/kikoeru-express](https://github.com/Number178/kikoeru-express) | 564 | JS | kikoeru 后端（RJ/BJ/VJ 码），ASMR 生态 |
| [kanasimi/work_crawler](https://github.com/kanasimi/work_crawler) | 4379 | JS | 多站小说/漫画下载，EPUB 输出管线 |

> 结论：fanbox 生态里 CLI 纯血工具少（hareku/fanbox-dl 最典型），扩展功能全（xuejianxianzun 系），付费内容一律要求已购 —— 引擎的 fanbox 模块应同时吃 web API（cookie）与 app 侧数据。

### 2.4 GUI 套壳候选（对标 pixez-flutter / Pixeval 的同类与替代）

| 仓库 | 星 | 语言 | 平台 | 要点 |
|------|----|------|------|------|
| [Notsfsssf/pixez-flutter](https://github.com/Notsfsssf/pixez-flutter) | 13351 | Dart | 全平台 | 用户主力。免代理直连（image proxy）、ugoira |
| [Pixeval/Pixeval](https://github.com/Pixeval/Pixeval) | 3199 | C# | Win | 用户主力。WinUI3 |
| [CeuiLiSA/Pixiv-Shaft](https://github.com/CeuiLiSA/Pixiv-Shaft) | 8313 | Kotlin | Android | 直连，aria2 集成，GPL-2 |
| [ultranity/Pix-EzViewer](https://github.com/ultranity/Pix-EzViewer) | 1300 | Kotlin | Android | Pix-EzViewer 增强续作 |
| [darriousliu/PiPixiv](https://github.com/darriousliu/PiPixiv) | 275 | Kotlin | **Win/Linux/macOS/Android/iOS** | Compose Multiplatform 全平台，OAuth+Cookie 双登录，下载队列，小说 AI 翻译，F-Droid 上架 —— 跨平台 GUI 最接近我们目标形态的开源参考 |
| [pixes-app/pixes](https://github.com/pixes-app/pixes) | 318 | Dart | 全平台 | Flutter 全平台 |
| [asadahimeka/pixiv-viewer](https://github.com/asadahimeka/pixiv-viewer) | 932 | Vue | PWA | 多端样式、RefreshToken/OAuth/Cookie 三登录、自定义 API/图床 |
| [ppixiv/ppixiv](https://github.com/ppixiv/ppixiv) | 253 | JS | Web | pixiv 网页增强（无限滚动等） |
| [DowneyRem/PixivSource](https://github.com/DowneyRem/PixivSource) | 1132 | JS | Android | Legado 书源：pixiv 小说阅读器路线 |
| [Mapaler/PixivUserBatchDownload](https://github.com/Mapaler/PixivUserBatchDownload) | 1199 | JS | 油猴 | userscript + **Aria2**（本地/远程）下载通道 |

### 2.5 网络层（直连/反代/风控）

| 仓库 | 星 | 语言 | 要点 |
|------|----|------|------|
| [mashirozx/Pixiv-Nginx](https://github.com/mashirozx/Pixiv-Nginx) | 2008 | Nginx | hosts + nginx 反代方案全家桶 |
| [URenko/Accesser](https://github.com/URenko/Accesser) | 1157 | Python | SNI RST 绕过（本地代理+自签证书） |
| [racpast/SNIBypassGUI](https://github.com/racpast/SNIBypassGUI) | 723 | C++ | nginx 反代绕 SNI 的 GUI 化产品 |
| [FreeNowOrg/PixivNow](https://github.com/FreeNowOrg/PixivNow) | 287 | Vue | serverless 前端+后端代理 |

### 2.6 灌水/排除名单（典型误报）

- `alchaincyf/fanbox`（vibe coding 工具，撞名）、`go-olive/olive`（直播录制）、`Kyrela/FixTweetBot`、`seriaati/embed-fixer` 等 —— 已按描述排除，登记册保留原始记录。

## 3. 引擎特性矩阵（综合各下载器优点，目标：单一 Python CLI 吸收全部）

### 3.1 发现源（Sources）
- Pixiv：用户作品 / 用户收藏(含私密) / 关注新作品 / 好P友新作 / 标签搜索 / 各周期榜单（日/周/月/男/女/AI 等）/ 关联作品 / 标题+说明搜索 / 特定画师 / 手动 JSON/ID
- FANBOX：supporting / following / 指定 creator / 单 post（付费内容需已购，FANBOXSESSID）
- Sketch：画师作品流（PixivUtil2 有先例）
- 扩展位：Danbooru 等 booru 系、Kemono 镜像（KToolBox/gallery-dl 先例）

### 3.2 过滤器
- 类型（插画/漫画/ugoira/小说）、标签黑/白名单（含作用域）、收藏数阈值、日期范围、收藏/浏览比、AI 生成标记

### 3.3 下载与可靠性（v1 已验证的纪律 + 各家之长）
- 页级断点续传 + Content-Length 完整性校验（v1）
- 熔断防雪崩、死信队列、FIFO/RR/SJF 防饥饿调度（v1）
- 下载历史幂等去重（gallery-dl archive / PixivBatchDownloader）
- 并发与限速可配、代理全局可配、可选 aria2 外挂通道（Mapaler）
- 定时任务/增量模式（PixivBatchDownloader 定时爬取、PixivUtil2 bookmark_new_illust）

### 3.4 命名与元数据
- 模板化文件名 + 目录策略（`{artist}/{title}` 或 fanbox 的 plan 分层），非法字符净化（v1/gallery-dl/PixivBatchDownloader 共性）
- 元数据 sidecar JSON（PixivUtil2 哲学）、XMP/EXIF 写回（PixivUtil2）、作者档案 JSON

### 3.5 后处理
- ugoira：ZIP 帧包 + delays 元数据 → WebP/WebM/GIF/APNG/MP4（FFmpeg + mkvmerge 精确时序；gallery-dl/PixivBatchDownloader/PixivUtil2 三家实现可考）
- 小说：TXT / EPUB（PixivBatchDownloader/work_crawler）
- pHash 去重（v2 WORKFLOW-V3 已规划）

### 3.6 账号与风控
- 多账号池（v2 已有）+ refresh_token 自动刷新（v1 纪律：全局串行刷新、原子落库）
- PKCE 授权辅助（gppt/ZipFile OAuth flow 生态）
- 直连方案：app-api SNI 直连（pixivpy ByPassSniApi）、pximg 防盗链 Referer 处理、nginx/hosts 外挂（mashirozx/SNIBypassGUI）、Accesser 本地证书代理
- 429/403 礼遇策略：退避、休眠、明确 404 才标 dead（v1 风险手册）

### 3.7 形态（核心先例：PixivBiu）
- `core`：Python CLI/库 = 全部能力（headless 可用，JSON stdout，v1 风格）
- `serve`：同一核心暴露 HTTP API（PixivBiu Core 形态）→ GUI 壳全靠它
- `gui`：各端壳（win/linux = Web/Compose/Tauri；android = 壳或 Termux 调 CLI）
- GUI 只做壳：浏览/任务管理/队列可视化，全部业务走 core API

## 4. 对接 v2（Pixiv-scanpic）的判断

- v2 的 `PlatformAdapter` 契约与上述引擎的 extractor 层同构 —— 引擎应**实现为 v2 的 PixivAdapter 的完全体**，并保持"核心只认标准化 DTO"边界（docs/CRAWLER-BOUNDARY.md）。
- v2 已有：账号池+TokenVault、任务表 worker、thumb_only 门控、熔断/校验/调度/死信（已移植）。
- 引擎需补齐 v2 未覆盖的：FANBOX/Sketch/小说源、ugoira/EPUB 后处理、命名模板、下载历史幂等、直连网络层、refresh_token 刷新（v1 纪律）。
- 冲突点：v1 的全局黑名单 `skipped` 语义 vs v2 的按频道评分 —— 引擎层应保留**机械黑名单**（防垃圾/防重复下载）而把"喜好"留给频道评分，两层语义不混。
