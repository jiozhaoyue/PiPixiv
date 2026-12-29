# PixAll 产品需求规范（Product Requirements）

> 定位：跨平台 Pixiv 生态全能引擎、多形态客户端与可选 AI 偏好系统；**GPL-3.0-or-later** 公开开源。
> 最高红线：**彻底零历史兼容**——采用全新数据库 Schema、单一 `{placeholder}` 命名模板 DSL 与版本化 `/api/v1/*` 接口，严禁引入旧版本兼容层、旧模板语法或旧库导入逻辑。

## 1. 七大业务域

### 1.1 全平台内容采集
- **Pixiv（P1）**：插画、漫画、动图（Ugoira）、小说（含系列合并）。来源覆盖：指定画师全量、用户作品、用户收藏（含私密）、关注画师新作、好P友新作、标签搜索、全周期榜单（日/周/月/男/女/AI）、关联作品、标题与说明搜索、手动 ID/JSON 列表。
- **FANBOX（P2）**：`supporting` / `following` / 指定 `creator` / 单 `post`；覆盖图片、图片集、音频、视频、文件附件、小说全文与 BOOTH 商品链接；付费内容仅限已购账号合法访问（Cookie 认证）；可选按赞助方案分层存目录。
- **Sketch 与 BOOTH（P3）**：画师 Sketch 作品流、BOOTH 商品图与附件。
- **第二平台（P4）**：Danbooru 等 booru 系图站（Kemono 与 ASMR 独立立项，不进本仓主线）。
- **双模式原生并存**：已知画师/榜单支持全自动直下归档；推荐流/标签探索支持深海探索（缩略图先入库 → 评分/滑卡门控 → 高分升级原图）。
- **增量停止**：发现流连续命中已入库记录达到阈值后自动停止翻页。

### 1.2 可靠下载与落盘归档
- 页级身份 `(platform, creator_id, post_id, page)` 与断点续传。
- `Content-Length` 与落盘字节强校验，不匹配即物理删除并重试。
- 熔断防雪崩：连续限流或断连达到阈值即硬停全体 worker。
- 状态分离：`cloud_status`（`active` / `deleted` / `hidden`）与 `file_status`（`pending` / `downloading` / `downloaded` / `failed` / `dead`）解耦；404 只记云端删除并保留本地绝版文件，重试超限才进 `dead`（须手动特赦重试）。
- 防饥饿三调度：`fifo` / `round_robin` / `shortest_job_first`。
- 下载历史表幂等防重下，支持可选 `sha256` 与感知哈希 `pHash` 拦截换 ID 重传。
- 真异步并发（`asyncio.Semaphore` 消费 `download_workers`）与任务级 `pause` / `resume` / `cancel` / `retry_failed` / `pardon_dead`，附统一批次 ID。
- 目录与命名：单一 `{placeholder}` 模板 DSL，画师目录锚定 `creator_id`，画师改名自动合并旧目录。
- 物理快照版本控制：仅文本字段变化时更新数据库；页数或文件 URL 变化时重命名保留旧版离线备份再重下。
- `sidecar` 元数据双写：`author_profile.json` + `works_metadata.json` 与 DB 双写，冲突以本地 `sidecar` 为准。
- 异步后处理（失败不影响原下载状态）：动图 ZIP 永存并异步转 WebM（默认）/GIF/WebP/APNG/MP4（精确帧时序）、小说 TXT+EPUB 双输出与系列合并、头像与封面下载、可选 XMP/EXIF 写回、可选 `aria2` 外挂通道。
- 本地检索导出：按标签筛选已入库子集并导出元数据表/JSON。

### 1.3 机械规则过滤
- 黑名单（标签/画师/关键词）：`global` / `account` / `target` 三级作用域 + 立即否决，在入队下载前拦截，不进下载状态机。
- 画师白名单模式：仅下载命中该画师指定标签的作品。
- 回溯审计：规则变更后支持一键重评 `pending` 队列。
- 导入导出：JSON / TXT / YAML / TOML / CSV 一格式一模块，增量去重插入。

### 1.4 多账号池、风控、网络与批量关注
- 10+ 账号池与健康分（配额/429/活跃度）：公共目标动态路由、私有目标强绑定账号。
- 行为拟人化（间隔抖动、活跃时段曲线）与风控三档预设（`conservative` / `standard` / `aggressive`）。
- `refresh_token` 全局串行刷新与原子写回（防并发 401 轮换覆盖）。
- PKCE/2FA 授权登录、失效告警与一键重授权。
- 批量关注管理：多账号批量关注/取关、账号与目标清单映射、在线关注列表同步与差异报告。
- 网络可达性：全局代理 + 单账号可选覆盖 + 通道探测 + `pximg` 防盗链 `Referer` 与图片反代端点。
- 轻量 `monitor` 模式：轮询账号状态与关注变更日志。

### 1.5 AI 偏好训练与深海探索（可选 `[preference]` 模块）
- 多频道独立审美隔离（同一张图在不同频道拥有独立评分与标签权重）。
- WD14 客观标签打底（全局共享）。
- **AMD ROCm / 外接推理优先**（见 [amd-rocm-inference.md](../../research/amd-rocm-inference.md)）：Linux 走 ONNX Runtime **MIGraphX EP**（`gfx1200` 等 RDNA 3/4），Windows 走 **DirectML EP**，无独显端支持 **外接 HTTP GPU 推理节点**（`worker-gpu`），严禁假设 CUDA，重型运行时不打包进主 App。
- 软删除即当前频道极度负样本（不物理销毁），并写入页级墓碑锁（自动全量抓取默认跳过，仅显式解除墓碑才重下）。
- SM-2 记忆曲线衰减复评队列。
- LLM 评价文本提炼为标签与澄清问答队列（统一对接 OpenAI 兼容 HTTP 端点）。
- 逆向以图搜源级联（直接复用 `PicImageSearch`：本地缓存 → SauceNAO → Ascii2D/IQDB）。
- 小说 AI 翻译接口预留、跨平台标签映射降权、按频道导出标准 JSON 与轻量 ONNX 模型。

### 1.6 调度、通知、多端同步与全形态笛卡尔分发
- **App 优先交付**：公开版本以跨平台原生风格 App 为第一优先级交付物，核心引擎（CLI/库/Docker）作为配套底座。
- **笛卡尔矩阵产物与 CI**（见 [cartesian-release-matrix.md](../../research/cartesian-release-matrix.md)）：覆盖 OS（Windows/Linux/macOS/Android/iOS/Web）× Arch（x64/arm64/arm64-v8a）× 产物（安装包/AppImage/DMG/APK/IPA/Web 静态包/wheel/Docker 多架构/按需推理插件）。
- 单仓全形态部署：通过配置切换角色（本机直跑 / NAS 与云服务器 Docker 7×24 全功能 / VPS 轻量 `monitor` / 独立 GPU 算力节点）。
- 三后端存储：SQLite（默认零依赖）/ PostgreSQL（可选 `pgvector`）/ MySQL。
- 内置常驻调度器（定时拉新/续队列/复评推送）+ 兼容外部 cron/系统计划任务。
- 声明式 YAML/TOML/JSON 工作流预设（不建设脆弱拖拽画布）。
- 通知渠道：本地桌面通知 / Telegram Bot / Webhook。
- 可选多端同步（自建或 WebDAV）：同步下载历史与规则，防跨端重复下载。

### 1.7 同构客户端基座与全局基线
- **已锁定唯一上游客户端基座**：全部桌面与移动端收敛至 **`darriousliu/PiPixiv`**（单仓整并形态：根目录保留上游 Kotlin/Compose Multiplatform 工程与 `upstream` 只读追踪，引擎位于 `engine/`），保持其原生风格，通过 `engine/openapi.json` 自动生成的 API 客户端对接 `src/pixall/`，彻底淘汰旧临时手写单文件前端。
- 入口形态：CLI（`pixall`，含 `--json` stdout）、Python 库（`import pixall`）、HTTP+WS 服务（`pixall serve`）。
- Android 目标：双模全能（离线外出独立刷图/管号/下载 + 一键切换连接远程引擎）。
- 完整功能面：推荐/搜索/六档榜单/关注新作/画师页/收藏夹/关注列表/多页大图/R-18 与 AI 角标/评论/收藏关注写操作/动图播放 + 下载驾驶舱 + 小说阅读器 + 偏好滑卡入口。
- 全局强制：**唯一深色主题** + **单入口中英双语 i18n 一等公民**。

## 2. 工程难度分级

| 等级 | 议题 | 核心难点 |
|---|---|---|
| ★★★★★ | 全范围复杂度控制 | 多产品域叠加等同多个大型开源项目；必须以 `.trellis/spec/` 与闭环门禁防止半成品 |
| ★★★★★ | Android 双模内嵌引擎 | 嵌入式 Python 与 `httpx`/`sqlalchemy`/`ffmpeg`/ONNX 跨 ABI 打包、后台保活、存储权限与包体预算 |
| ★★★★☆ | 反风控与跨境网络 | DNS 污染与 TLS SNI 阻断、非官方契约变动、token 轮换竞态、FANBOX Cookie/Cloudflare 与同 IP 风控 |
| ★★★★☆ | Compose 五端完整客户端 | 瀑布流回收性能、多端一致性、Ugoira 帧同步、EPUB 渲染与后端热切 |
| ★★★★☆ | AMD/ONNX 本地 AI 偏好 | ROCm/DirectML/ONNX 兼容、缩略图门控召回、多频道负样本与衰减调参、LLM 成本 |
| ★★★☆☆ | 长尾站点与快照一致性 | FANBOX 付费分层、Sketch/BOOTH/Danbooru 维护、改名合目录、物理快照与 `pHash` 去重 |
| ★★★☆☆ | 三后端 ORM 与多端同步 | SQLite/PG/MySQL 方言迁移、离线多端规则/墓碑合并冲突 |
| ★★★☆☆ | 媒体后处理精工 | Ugoira 变帧率时序对齐（FFmpeg+mkvmerge）、合规 EPUB 3 系列合成（复用成熟库） |

## 3. 明确边界与合规

- 不碰自动注册账号、购买会员与未购付费内容解锁。
- 公开仓严禁提交真实抓图、凭据/Cookie、个人本机绝对路径与个人画师清单。
