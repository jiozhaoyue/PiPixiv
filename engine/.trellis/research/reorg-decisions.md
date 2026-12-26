# PixivALL 全仓评估与 4×10 对齐台账

> 状态：第 1、2、3 大类共 30 项全部定案，进入最后一轮第 4 大类（文档体系、资产清理与迁移验收，10 问）
> 基线提交：`f03cb7f`（`master`，已与 `origin/master` 对齐，工作区干净）
> 仓库规模：590 个文件（不含 `.git/`），核心代码 `pixall/` 5,920 行（含 `webui/index.html` 933 行与 93 个 `def test_`），`Pixiv-scanpic/src+tests` 1,808 行，`research/` 232 文件（3.5 MB），`legacy/` 55 文件（360 KB），`Pixiv-what/` 40 文件（280 KB），`docs/` 11 文件（76 KB）

## 1. 现状白纸评估（实测证据）

### 1.1 目录与工程形态混乱

- 根目录缺少 `README.md`、`LICENSE`、`pyproject.toml` 与权威 `SPEC.md`；主包嵌套在 `pixall/pixall/`，许可文件藏在 `pixall/LICENSE`（GPL-3.0）。
- CI 工作流 `.github/workflows/ci.yml` 仅监听 `pixall/**`，忽略其余目录。
- 并存两套互不相干的后端/ORM/API：`pixall/pixall/` 与 `Pixiv-scanpic/src/backend/`。
- `Pixiv-scanpic/` 混入 172 个文件，其中大量是 `.trellis/` 脚本与 `.github/copilot/` 旧框架残留，且存在 4 个 0 字节占位数据文件（`danbooru_aliases.json`、`danbooru_implications.json`、`danbooru_tags.json`、`wd14_tags.csv`）。
- 根目录存在空目录 `.tmp-search/`。
- `research/raw/` 含 74 个 0 字节 `.err` 空文件。

### 1.2 文档漂移与正面冲突

| 冲突点 | 文档 A | 文档 B | 现状问题 |
|---|---|---|---|
| 主题基线 | `docs/FIGMA-SOURCE.md` 仍保留浅色令牌 `#FAFAFA` / `#FFFFFF` | `docs/UI-COPY.md` / `docs/WEBUI.md` / `docs/HANDOFF-2026-11-15.md` 规定唯一深色主题 | 文档自相矛盾，且浅色与 L0-33 冲突 |
| i18n 双语 | `PROJECT.md` 与 `docs/REQUIREMENTS.md` 写「中文为主文档，README 英文节选」 | 全局规则 L0-51 要求界面/文档站/设置页/CLI 默认中英双语一等公民 | 需明确是否全量 i18n 或显式豁免 |
| 进度失真 | `pixall/README.md` 仍写「Phase 0 / M0.2 进行中」 | `docs/ROADMAP.md` 与 `docs/HANDOFF-2026-11-15.md` 写 M0.2~M1.5 已完成、WebUI 已可用 | 入口 README 严重滞后 |
| 刷新凭证矛盾 | `docs/NETWORK.md` 明确警告 `REFRESH_CLIENT_ID/SECRET` 实测报错勿用于刷新 | `pixall/pixall/config/defaults.toml` 与 `accounts/oauth.py` 仍保留并回退该对凭证 | 配置与实测结论相反 |
| 术语与决策分层 | 根 `CONTEXT.md`（v1 冻结）、`Pixiv-scanpic/CONTEXT.md`、`docs/v1-v2-reconciliation.md`、`Pixiv-scanpic/WAYFINDER-分析报告.md`、`.scratch/` 16 票并存 | `PROJECT.md` 决策台账与 `docs/REQUIREMENTS.md` | 新接手者极易误引作废文档 |
| 敏感/本机路径泄漏 | `docs/HANDOFF-2026-11-15.md` 含个人 Windows 盘符与用户目录绝对路径（已清理脱敏） | `.gitignore` 声明禁止本地绝对路径入库 | 公开仓文档残留个人本机路径 |

### 1.3 仓库卫生与已提交脏资产

- `pixall/36185065/151819114_p0.jpg`（2.55 MB 真实抓图）与 `151819114.json`、`works_metadata.json` 已提交进 Git，违背 `.gitignore`「抓取结果不得入库」。
- `pixall/pixall.toml` 将本机代理 `http://127.0.0.1:7897` 作为用户配置直接提交，缺少 `pixall.example.toml`。

### 1.4 源码实现度与架构缺陷（文档宣称 vs 代码实测）

- **`download/jobs.py` 硬编码 `PixivAdapter`**：未走平台注册表，无法分派 `fanbox` 等其他平台。
- **`download/worker.py` 伪并发与未接线**：
  - `run_once()` 为串行 `for` 循环，未消费 `download_workers = 3` 配置；
  - 小说分支（L113-L119）仅创建 0 字节空 `.txt` 即标记 `downloaded`；
  - `postproc_queue` 仅 `append` 无消费者；
  - `rules/scope.py`、`rules/retroactive.py`、`net/channel.py`、`postproc/novel_epub.py`、`postproc/novel_txt.py` 未接入主流程（违反 L0-47）；
  - 404 直接标 `dead`，把「云端删除」与「重试超限死信」混用；
  - `_dest_for` 中 `creator_dir` 仅拼 `creator_id`，忽略画师名。
- **`postproc/novel_epub.py` 手写 XML/ZIP**：未复用成熟库（对照 L0-45），封面未写入 OPF manifest/spine，硬编码 `<dc:language>zh</dc:language>`，且零调用。
- **`server/app.py` 工程缺陷**：路由无 `/api/v1` 版本前缀，`/pixiv/*` 透传与引擎接口混挂；`session_factory()` 打开的会话未关闭；CORS 为 `allow_origins=["*"]`；版本号硬编码 `"0.0.1"`。
- **`cli/main.py` 越层与缺失**：直接 `import PixivAdapter` 并复制了 `JobRunner` 逻辑；缺少 `--json` stdout、缺少 `sentry` / `postproc` / `daemon` / `rules retroactive` 子命令。
- **`accounts/vault.py` 安全偏弱**：仅 XOR 混淆，且无密钥环境变量时静默退回 `plain:` 明文存储。
- **本机验证环境**：当前默认 `PATH` 仅有 `python3`（3.14.10）与 `uv`，未安装 `pytest`/`ruff`（后续迁移验绿可用 `uv` 建隔离环境，注意 CI 目前仅测 Python 3.10 / 3.12）。

### 1.5 目标极简架构备选对比（白纸评估，L0-09）

| 方案 | 目录形态 | 核心优点 | 主要代价 / 风险 |
|---|---|---|---|
| **A. 标准 `src/` + `apps/` 单仓（推荐候选）** | `src/pixall/` + `apps/webui/` + `apps/compose/` + `tests/` + `docs/` + `research/` + `legacy/`（按拍板瘦身） | Python 打包标准（`src-layout`），根级统一 `pyproject.toml`/`SPEC.md`/`README.md`/`LICENSE`，无嵌套 `pixall/pixall/`，CI 覆盖全仓 | 需一次性迁移导入路径与 CI，短期改动面大 |
| **B. 多包 Monorepo** | `packages/core` + `packages/preference` + `apps/*` | 依赖边界物理强隔离 | 单人维护阶段工作区与发版编排偏重 |
| **C. 纯 Python 核心仓 + GUI 拆仓** | 根仓仅 `src/pixall/` + `tests/` + `docs/` | 极简发包与依赖清晰 | 跨仓联调 API 契约成本高 |
| **D. 维持 `pixall/pixall/` 仅整理文档** | 原目录不动 | 迁移风险最小 | 根级不规整、`src/` 诉求未满足、双轨并存问题仍在 |

## 2. 业务需求全景（全量还原：你到底要什么 + 哪些最难）

> **最高原则（已锁定）**：**彻底零历史包袱、严禁任何 v1 兼容**（不兼容 `%xx%` 旧模板、不导入旧 `pixiv_master.db`、不保留双轨兼容层，完全按白纸最优方案设计）。

### 2.1 你业务上想要的全部功能（按 7 大业务块，零遗漏）

1. **全平台内容采集（抓什么）**
   - Pixiv 全类型：插画、漫画、动图（Ugoira）、小说（含系列合集）。
   - Pixiv 全发现源：指定画师全量、用户作品、用户收藏（含私密）、关注画师新作、好P友新作、标签搜索、全周期榜单（日/周/月/男/女/AI 等）、关联作品、标题+说明搜索、手动 ID/JSON 列表。
   - FANBOX（P2）：supporting / following / 指定 creator / 单 post；图片、图片集、音频、视频、文件附件、小说全文、BOOTH 商品链接；付费仅限已购（Cookie 认证）；可选按赞助方案分层存目录。
   - Sketch 与 BOOTH（P3）：画师 Sketch 流、BOOTH 商品图与附件。
   - 第二平台（P4）：Danbooru 等 booru 系图站。
   - 双抓取模式原生并存：已知画师/榜单走「全自动归档直下原图」；推荐/标签探索走「深海探索（先拉缩略图→偏好评分/滑卡→高分升级原图）」。
   - 翻页抓到连续已入库老数据时自动停止（增量省配额）。

2. **可靠下载与落盘归档（怎么稳稳存下来）**
   - 页级身份与断点续传：多页作品断在第 N 页时，重启只补剩余页。
   - `Content-Length` 强校验：截断坏图立即删并标失败重试。
   - 熔断防雪崩：连续限流/断连即硬停全部 worker，防止把整队列误标失败。
   - 死信队列与云端删除分离：404 只记云端删除并保留本地绝版文件；仅重试超限进死信，须手动特赦重试。
   - 防饥饿三调度：FIFO / Round-Robin / 最少剩余优先（SJF），防单个高产画师饿死队列。
   - 去重：下载历史幂等防重复 + 可选文件哈希/感知哈希（pHash）拦换 ID 重传。
   - 真并发与任务控制：任务可暂停、恢复、取消、重试失败项、特赦死信，并带批次追踪 ID。
   - 目录与命名：自定义模板 DSL（单一 `{placeholder}` 语法，彻底弃用旧 `%xx%`）；画师改名自动合并旧目录，防分裂双目录。
   - 物理快照版本控制：仅标题/标签变时只改 DB；页数或文件 URL 变时重命名保留旧版离线备份再重下。
   - `sidecar` 元数据双写：`author_profile.json` + `works_metadata.json` 与 DB 双写，冲突以本地 `sidecar` 为准。
   - 后处理异步解耦（失败不损原文件）：动图 ZIP 永存并异步转 WebM（可选 GIF/WebP/APNG/MP4，精确帧时序）、小说 TXT+EPUB 双输出与系列合并、头像与封面下载、可选 XMP/EXIF 元数据写回、可选 `aria2` 外挂通道。
   - 按标签检索已入库子集导出元数据表/JSON（提取自 `otakuroom`）。

3. **机械规则过滤（什么直接不抓）**
   - 标签/画师/关键词黑名单（`global` / `account` / `target` 三级作用域 + 立即否决，命中不进下载状态机）。
   - 画师级白名单模式（只下命中指定标签的作品）。
   - 规则变更后一键回溯重评待下队列。
   - 全主流格式导入导出（JSON/TXT/YAML/TOML/CSV），增量去重插入。

4. **多账号池、风控、网络与批量关注（怎么活下去、不封号）**
   - 10+ 账号池、健康分（配额/429 历史/活跃度）动态路由（公共目标负载均衡、私有目标强绑定账号）。
   - 行为拟人化（间隔抖动、活跃时段曲线）+ 风控三档预设（保守/标准/激进）。
   - `refresh_token` 全局串行刷新与原子写回（防并发 401 轮换覆盖）。
   - PKCE/2FA 浏览器授权登录与失效告警一键重授权。
   - 多账号批量关注/取关、账号-清单映射、在线关注列表同步与差异报告（并入 `Pixiv-follow-tool`）。
   - 网络可达性：全局代理 + 每账号可选覆盖 + 直连/反代探测 + `pximg` 防盗链 `Referer` 与图片反代端点。
   - 轻量 `sentry` 监控模式：轮询账号状态与关注增删日志。

5. **AI 偏好训练与深海探索（`[preference]` 可选模块）**
   - 多频道独立审美隔离（同一张图在不同频道有各自评分与标签权重）。
   - WD14 客观标签打底（全局共享）。
   - 轻量 ONNX 视觉评分层（AMD GPU / ROCm / ONNX 优先，不假设 CUDA）。
   - 软删除 = 当前频道极度负样本（不物理销毁）。
   - 记忆曲线（SM-2）衰减复评队列。
   - LLM 提炼自由文本评价为标签 + 澄清问答队列。
   - 逆向以图搜源级联（本地缓存 → SauceNAO → Ascii2D/IQDB）。
   - 小说 AI 翻译接口预留。
   - 跨平台标签映射与降权；偏好模型按频道导出标准 JSON + 轻量 ONNX。

6. **调度、通知、多端同步与全形态部署（怎么自动化、放哪跑）**
   - 单仓全形态通吃：本机直跑、NAS/云服务器 Docker 7×24 全功能（主库+爬取+WebUI）、VPS 轻量 `sentry`、独立 GPU 算力节点。
   - 存储三后端：SQLite（默认零依赖）/ PostgreSQL（含可选 `pgvector`）/ MySQL。
   - 内置常驻调度器（定时拉新/续队列/复评推送）+ 兼容外部 cron/系统计划任务。
   - 声明式 YAML/TOML/JSON 工作流预设（替代脆弱拖拽画布）。
   - 通知渠道：本地桌面通知 / Telegram Bot / Webhook。
   - 可选多端同步（自建或 WebDAV）：同步下载历史与规则，防跨端重复下载。
   - 分发形态：pip 包 / 单文件可执行 / Docker 镜像 / Android APK。

7. **客户端交互（人怎么用）**
   - CLI（`pixall`，覆盖一切能力 + JSON stdout）、Python 库（`import pixall`）、HTTP+WS 服务（`pixall serve`）。
   - 浏览体验：推荐流 / 搜索 / 六档榜单 / 关注新作 / 画师页 / 收藏夹页 / 关注列表页 / 多页大图详情 / R-18 与 AI 角标 / 评论区 / 点赞收藏关注写操作 / 动图播放。
   - 下载驾驶舱：建任务 / 队列进度 / 暂停取消重试 / 规则管理 / 账号池健康分 / 实时日志。
   - 小说阅读器（TXT/EPUB 渲染，AI 翻译预留）。
   - 偏好训练入口（滑卡打分 / 频道切换 / 衰减复评队列）。
   - 双客户端形态：零构建深色单文件 WebUI（`apps/webui/`）+ Compose Multiplatform 原生端（`apps/compose/`，含 Android 双模：离线独立下载 + 切远程引擎）。
   - 全局强制：唯一深色主题（L0-33）+ 单入口中英双语 i18n 一等公民（L0-51）。

### 2.2 真实工程难度分级（哪些最难、为什么难）

| 难度 | 模块 / 问题 | 为什么难 |
|---|---|---|
| ★★★★★ | **Android 双模内嵌完整引擎** | Chaquopy/CPython 打包 `httpx`/`sqlalchemy`/`pydantic`/`ffmpeg`/ONNX 跨 ABI 兼容、系统后台杀进程保活、存储权限与 APK 体积预算（L0-48） |
| ★★★★★ | **范围本身（「全都要」）** | 同时做下载引擎 + 多平台爬虫 + 浏览器/桌面/手机客户端 + 多端同步 + 养号 + AI 偏好 + 批量关注 + 调度通知 + 云部署，等同 4～5 个大型开源项目叠加；最大风险是无硬性 Spec 与分期 Gate 导致处处半成品 |
| ★★★★☆ | **反风控、账号池与跨境网络** | DNS 污染 + TLS SNI 阻断必须走代理/反代；Pixiv app-api 无官方契约随时变签名/限流；`refresh_token` 轮换竞态；FANBOX Cookie/Cloudflare 失效；多账号同 IP 关联风控 |
| ★★★★☆ | **Compose 五端完整客户端** | 瀑布流高性能回收、多端一致性、Ugoira 帧同步播放、EPUB 阅读器、本地/远程引擎热切、双语排版 |
| ★★★★☆ | **AMD/ONNX 本地 AI 偏好闭环** | 非 CUDA 环境（ROCm/DirectML/ONNX）兼容性、缩略图评分门控召回率、多频道负样本与衰减参数调优、LLM 成本与稳定性 |
| ★★★☆☆ | **长尾站点 + 增量/快照一致性** | FANBOX 付费/全媒体/plan 分层、Sketch/BOOTH/Danbooru 协议维护、画师改名合目录、物理快照与 `sidecar` 冲突仲裁、换 ID `pHash` 去重 |
| ★★★☆☆ | **三后端 ORM + 多端同步合并** | SQLite/PG/MySQL 方言差异与 Alembic 迁移、多端离线改规则/软删后的冲突解决 |
| ★★★☆☆ | **媒体后处理精工** | Ugoira 变帧率 delay 精确合成（FFmpeg+mkvmerge）、小说系列章节合并/封面/插图合规 EPUB 3（须改用成熟库） |

## 3. 4×10 对齐路线图

1. **大类 1：架构与仓库布局（10 问）** — ✅ 已收口
2. **大类 2：核心需求与功能边界（10 问）** — ✅ 已收口（R3/R5 已按「全都要 + 彻底零历史兼容」定案）
3. **大类 3：工程规范与技术门禁 Spec（10 问）** — ✅ 已收口
4. **大类 4：文档体系、资产清理与迁移验收（10 问）** — 进行中（等待拍板）

## 4. 已拍板结论

### 大类 1：架构与仓库布局

| 编号 | 决策结论 | 来源 |
|---|---|---|
| A1 | 标准单仓 `src/pixall/` + `apps/webui/` + `apps/compose/` + `tests/` + `docs/`，根级统一 `pyproject.toml` / `SPEC.md` / `README.md` / `LICENSE` | 实现者判定（用户授权） |
| A2 | `PixAll` 唯一主产品，`Pixiv-scanpic` 偏好能力并入 `src/pixall/preference/`（可选依赖组 `[preference]`） | 已拍板 |
| A3 | 单一 Python 核心库 + 三薄壳（CLI / HTTP+WS / sentry），业务 100% 在核心层 | 已拍板 |
| A4 | 双轨 API：浏览态 `/upstream/pixiv/*` + `/pximg/*`，引擎态版本化 `/api/v1/*` | 已拍板 |
| A5 | 严格端口/适配器 + 平台注册表动态分派，按需复用成熟开源库（`gallery-dl`/`gppt`/`ebooklib`/`ffmpeg`） | 已拍板 |
| A6 | SQLite / PostgreSQL（可选 `pgvector`）/ MySQL 三后端 ORM 抽象 + `sidecar` Local First 双写仲裁 | 已拍板 |
| A7 | 并入 R1：全场景单仓通吃（本机 / NAS 或云 Docker 7×24 / VPS 哨兵 / GPU 算力节点） | 已拍板 |
| A8 | 并入 R2：Android 产品目标为双模全能（离线独立 + 远程切换）；内嵌技术选型由实现者负责 | 已拍板 |
| A9 | 保留零构建单文件 WebUI（`apps/webui/`），后续并行建设 Compose Multiplatform（`apps/compose/`） | 已拍板 |
| A10 | 单入口中英双语 i18n 一等公民（L0-51）+ 唯一深色主题基线（L0-33） | 已拍板 |

### 大类 2：核心需求与功能边界

| 编号 | 决策结论 |
|---|---|
| R1 | 全场景单仓通吃：配置切换角色（本机 / NAS 或云 Docker 7×24 / VPS 轻量哨兵 / 独立 GPU 节点） |
| R2 | Android 双模全能：离线外出独立刷图/管号/下载 + 一键切远程引擎 |
| R3 | 双模式原生并存（无兼容包袱）：已知画师/榜单直下归档 + 推荐/标签探索走缩略图评分门控 |
| R4 | 平台分期：P1 Pixiv（全类型）→ P2 FANBOX（已购+免费全类型）→ P3 Sketch/BOOTH → P4 Danbooru 系（Kemono/ASMR 独立立项） |
| R5 | **彻底零历史兼容**：不兼容、不导入旧 v1 `pixiv_master.db` 或旧 `%xx%` 模板（对齐 L0-08） |
| R6 | `[preference]` 全量按阶段启用：多频道隔离 + WD14 + 轻量 ONNX 评分（AMD 优先）+ 软删强负样本 + SM-2 复评 + LLM 提炼 + 反搜 + 小说 AI 翻译接口 |
| R7 | 账号域全收编：10+ 账号池、健康分与拟人化、PKCE/2FA 一键重授权、批量关注/取关/同步对比报告、`sentry` 轮询 |
| R8 | 后处理全保留为可配置模块：全新单一 `{placeholder}` 模板 DSL（无 `%xx%` 兼容）、改名合目录、物理快照、动图 ZIP 永存+异步转 WebM（可选多格式）、小说 TXT/EPUB 系列合并、头像封面、可选 XMP/EXIF 与 `aria2` |
| R9 | 内置常驻调度器 + 外部 cron 兼容 + 桌面/Telegram/Webhook 通知 + 声明式 YAML/TOML/JSON 工作流预设 |
| R10 | GPL-3.0 公开开源 + 严格隔离真实抓图/凭据/本机路径/个人清单 + 合规边界明示 + 可选 WebDAV/自建多端历史与规则同步 |

### 大类 3：绝对 Spec 与工程门禁

| 编号 | 决策结论 |
|---|---|
| S1 | 彻底零历史兼容：全新 Schema、单一 `{placeholder}` 模板语法、版本化 `/api/v1/*`，删除一切过渡层与旧数据兼容代码 |
| S2 | 状态严格解耦：`cloud_status`（`active`/`deleted`/`hidden`）与 `file_status`（`pending`/`downloading`/`downloaded`/`failed`/`dead`）分离；404 只记云端删除并保本地绝版，重试超限才进 `dead` |
| S3 | 真异步并发（`asyncio.Semaphore` 消费 `download_workers`）+ 任务级 `pause`/`resume`/`cancel`/`retry_failed`/显式 `pardon_dead` |
| S4 | 强制密文存储且缺失密钥 Fail-Closed；桌面优先系统钥匙环，服务端 AEAD 加密（AES-GCM/Fernet）；日志与 API 响应绝对脱敏 |
| S5 | 文件身份 `(platform, creator_id, post_id, page)`；目录锚定 `creator_id`（画师改名自动合目录）；下载历史幂等防重下 + 可选 `sha256`/`pHash` 拦换 ID 重传 |
| S6 | OpenAPI 强契约：统一错误体 `{code, message, detail, request_id}`、请求级 DB 会话自动释放、CORS 白名单配置化、非回环/远程部署模式强制鉴权 Token |
| S7 | 双层永不混用：机械黑白名单（`global`/`account`/`target` + 立即否决 + 回溯重评）在入队下载前拦截；偏好评分独立于多频道账本，两者绝不抵消 |
| S8 | 严格闭环门禁：所有入库模块必须具备真实调用链与单测，`downloaded` 落盘前必须校验真实内容 |
| S9 | 全仓门禁矩阵：`uv.lock` + `ruff`（lint+format）+ `mypy`/`pyright` + `pytest`（覆盖率门槛 + SQLite/PG/MySQL 容器测试 + i18n 词典对等性校验）+ wheel/Docker 构建校验 |
| S10 | 页级墓碑锁：探索/频道软删的 `(platform, post_id, page)` 写入墓碑，自动全量抓取默认永不补回，仅在用户显式解除墓碑时从源站重下 |

## 6. 追加强制修正（App 优先 / 笛卡尔矩阵 / ROCm / 禁异构重复维护）

- **公开主交付 = App 优先**：桌面与移动端 App 为第一交付优先级，CLI/库/Docker 为底座配套；笛卡尔矩阵 CI 蓝图已落盘 [cartesian-release-matrix.md](cartesian-release-matrix.md)。
- **AMD ROCm 与外接推理优先**：Linux 走 ONNX Runtime **MIGraphX EP**（官方已弃用通用 ROCm EP），Windows 走 **DirectML EP**，无独显端支持外接 HTTP GPU 推理服务（见 [amd-rocm-inference.md](amd-rocm-inference.md)）。
- **唯一客户端最终拍板**：**`darriousliu/PiPixiv`**（Kotlin + Compose Multiplatform，Apache-2.0，独立 fork `<repo_root>/darriousliu-fork/PiPixiv` 暂不脱离上游），已彻底移除本仓临时 `apps/webui/index.html` 与 `server/app.py` 静态挂载。
- **规则真源已提交推送**：`~/.local/share/chezmoi` 仅提交本次聚类重构规则与校验文件并推送远端。
- **历史调研整理保留**：原始资料留在 `research/`（2,420 仓登记册与工具链，已清 74 个 `.err` 空文件），提炼结论全部落盘 `.trellis/research/`（含 [ecosystem-synthesis.md](ecosystem-synthesis.md)）。
- **全局规则分类聚类重构**：已将 `~/.local/share/chezmoi/.rulesync/rules/` 全部核心/域/平台规则重构为分类聚类内部编号，并将 `L0-ARCH-01 禁异构多端重复维护` 置顶为 `[ARCH]` 首条（`ENG-ARCH-01` 同步拦截）。
