# PiPixiv × PixAll 架构基线与偏好学习流程规格书

- **Status**: Accepted
- **Date**: 2026-12-31（基于 2026-12-30 版本增补三轮 `/grill-me` 拍板条款）
- **Source**: 基于 [docs/handoff-architecture-strategy.md](../handoff-architecture-strategy.md) 与 2026-12-30 / 2026-12-31 两阶段 `/grill-me` 全量定稿；旧 [product-roadmap.md](product-roadmap.md) 已标为 `Superseded`。
- **Media Scope**: `pixall-engine` 与 `pixall-vision` 的抓取、打标、推理与偏好训练严格聚焦**视觉媒体（插画 / 漫画 / 动图）**；分域枚举规则契约统一覆盖 9 域（含 `NOVEL` 与 `COMMENT`），其中小说与评论域规则由 `PiPixiv` 本地数据库消费，引擎侧按需提供纯规则备份存储。

---

## 1. Round 0 已锁定战略基线

| 决策项 | 已锁定结论 |
|---|---|
| **价值与分发前提** | 自由软件运动为先（F-Droid / IzzyOnDroid / Obtainium / GitHub・Codeberg Releases / 包源），主干零功能裁切；废除旧笛卡尔矩阵、`store` 商业商店硬锁轨、`edition` 分裂开关、`npm @<scope>` 遗留确认项与 `plus-embedded` 实验分支 |
| **目标平台与唯一 WebUI** | **Android 16 (API 36)+ / Linux / Windows / Web（CMP `wasmJs` 同源 WebUI）**；iOS 与 macOS 维持剔除。App 与 WebUI 共用同一套 Compose Multiplatform UI，既有界面保持原貌，自有能力通过菜单 / Tab / 按钮入口注入；`web/` 保留 Next.js 16 官网静态介绍站职责 |
| **基底客户端（Q1）** | **`darriousliu/PiPixiv`**（单一 Compose MP UI 低侵入、F-Droid 纯净 FOSS 可复现构建、现成纯 Kotlin `ai.onnxruntime.*` 底座；桌面端补 `Portable.zip` 与 `portable.marker`；Web 端补 `wasmJs` 目标与浏览器适配层） |
| **仓库切分（Q2）** | **三仓解耦**：`PiPixiv-pixall`（客户端薄壳）+ `pixall-engine`（无头爬虫/库存中枢）+ `pixall-vision`（跨端打标与偏好学习，零权重入代码仓） |
| **产品定位（Q3）** | **对用户一体化 App/WebUI、对工程解耦双核**（Better Pixiv Client + Pluggable Backend Engine with AI）；客户端与引擎脱离对方均可独立闭环运行 |
| **在途代码处置（Q4）** | 完整收口既有 M1 与阶段 E 基线（`AiCuratedFeedScreen` `FileKit` 与 13 语、清理重复 `PiPixiv/engine/` 与旧工作流引用、跑通构建门禁与双引擎联调）后提交推送四仓 |

### 已排除候选（实测依据）

- `Pixeval/Pixeval`：README 明确写明仅建议宽屏 Android Pad 使用；动态库插件依赖桌面 ABI 与 native bootstrap，移动端受 W^X 限制。
- `Notsfsssf/pixez-flutter`：双 UI（`lib/page` + `lib/fluent`）、16 个自研本地插件、引入 `in_app_purchase`、零现成 ONNX 底座。
- `magic-cucumber/Pixiv-MultiPlatform`：定位专注于预览，缺少 `common/ai`、推理底座与完整阅读下载栈。
- `CeuiLiSA/Pixiv-Shaft`、`Tumber-ZM/PixOwO`、`Lopution/Parfait`、`pikura-app/pikura`、`normalllll/freepiv`、`gbandszxc/pyxidanthera`：单端/仅桌面/低星或协议未识别，均已淘汰。

### 便携包与统一插件契约（已定方向，细节待 Round 4 拍板）

- 跨三端统一契约：HTTP / WebSocket 本地或远程 Sidecar（`pixall-engine`）+ 声明式数据/模型包（`.ort` / `.gguf` / JSON 清单，SHA-256 校验）。
- 桌面根锚点解析顺序：环境变量显式覆盖 → 程序同级（Linux `AppImage` 取包外同级目录）存在 `portable.marker` → 系统标准目录。
- 便携目录结构：`App-Portable/` 集中容纳 `portable.marker`、`app/`、`data/`、`library/`、`modules/crawler/`、`modules/models/`。

---

## 2. 学习流程 Grill 决策台账

### Round 1：开箱即用冷启动与小白无感打标信号（已锁定）
- **冷启动种子**：混合冷启动——自动导入已有 Pixiv 收藏/关注作为初始种子，可选 20 张快速二选一校准，零账号场景直接基于公开榜单边看边学。
- **无感信号采集**：显式 + 弱隐式双权重——收藏/保存/左滑或右滑/软删/屏蔽为强信号；停留时长/放大/翻多页/秒划走作低权重弱信号，支持切换采集模式与单条撤销。
- **多频道 / 口味隔离**：底层全面可配置（支持按任意自定义频道、标签切片或介质拆分独立权重与探索，支持单图多归属）；出厂提供一套通用开箱预设，小白零配置直接使用。
- **交互形态**：正常看图流无感记录 + 极简可隐藏手势反馈，与独立「专注滑卡」高速排雷/校准模式并存。

### Round 2：替代 Pixiv 官方推荐、精排与防茧房（已锁定）
- **多路透明召回**：关注画师新作 + 收藏邻近/同画师 + 高权重标签组合检索 + 本地库存 + 公开榜探索池，每路权重透明可调，摆脱官方黑盒推荐。
- **可解释分层精排**：客观标签权重 + 视觉向量相似度 + 轻量个人评分头；单图展示命中词与加减分理由并支持点词一键纠偏。
- **防信息茧房与漂移适应**：可调探索配比（出厂预置如 80% 贴合 + 15% 邻近新画风 + 5% 陌生高分）+ SM-2 衰减复评队列；支持会话级一键切换纯口味或强探索。
- **三级渐进负反馈与可配置曝光台账（2026-12-31 修订）**：系统推荐流未打标条目处置策略完全由用户配置，**出厂默认为 `IGNORE_UNRECORDED`（不操作、不记录）**；可切换为 `WEAK_DISLIKE`（轻降权可复评）、`IMPLICIT_DISLIKE`（强不喜欢逐条落账，支持一键撤销）或 `PERMANENT_HIDE`（移出推荐流，人工撤销恢复）。收藏、喜欢、保存/下载、贴自定义标签均为可勾选豁免打标动作（默认豁免）。明确左滑强降权并在当前频道隔离，软删墓碑/拉黑写墓碑锁（均支持撤销）。

### 2026-12-31 增补决策：WebUI 适配、热度绕过、分域枚举、下载热切与外部控制台复用（已锁定）

- **CMP `wasmJs` 同源 WebUI**：
  - 复用 `wasmJs` 原生支持组件：Compose MP 1.13.0、Navigation 3、Coil 3、Room 3（OPFS Web Worker）、Ktor、`kotlinx.serialization`。
  - 抽离浏览器适配层：`mmkv-kotlin` → `localStorage`/IndexedDB；`OkHttp` + `Conscrypt` → Ktor Fetch 经 `pixall-engine` 同源反代解决 CORS / `Referer` / SNI；`pipixiv-onnxruntime` → 委派远端 `pixall-vision`；`nucleus-webview` → 表单 / Cookie / OAuth 回调；逐模块补齐 `wasmJsMain` `expect`/`actual`。
- **复用搜索机制与热度排序三档策略链**：
  - 复用 `SearchIllustQuery` 与现有搜索管线：① `popular-preview` 首屏速览（标明约 30 条预览上限）；② 展开翻页叠加 `users入り` 里程碑标签与 `date_desc` 时间窗切片拉齐深度结果；③ 支持选填自有 Premium 中转账号直调 `popular_desc`（含 `bookmark_num_min/max`）。界面显式标注当前档位与结果覆盖状态。
- **强类型跨仓分域枚举黑白名单（JSON Schema 单源驱动）**：
  - `RuleDomain`（9 域）：`HOME_RECOMMEND`、`SEARCH`、`RANKING`、`FOLLOWING`、`BOOKMARK`、`CRAWLER_ENQUEUE`、`AI_FEED`、`NOVEL`、`COMMENT`。
  - `RuleListKind`（3 类）：`BLACK`、`WHITE`、`ONLY_WHITE`。
  - `RuleEntityType`（9 类）：`CREATOR_ID`、`POST_ID`、`TAG_EXACT`、`TAG_REGEX`、`KEYWORD`、`SERIES_ID`、`AI_FLAG`、`RATING`、`ACCOUNT_ID`。
  - 冲突求值固定顺序：`域内白名单 → 域内黑名单 → 全局默认`，统一替代自由字符串分支判断。
- **下载高级模式 = 爬虫 & 双引擎无损热切**：
  - 下载页开启「高级模式」即展开爬虫策略与控制台入口。
  - `DownloadManager` / `DownloadStrategy` 与 `pixall-engine` / `LocalCrawlerRepository` 共用统一任务账本（`task_key = (illustId, index)` + 单调递增 `attempt_token` + 临时文件 HTTP `Range` 字节偏移 + 抓取游标 + 已完成跳过索引）。
  - 切换引擎时原引擎挂起刷盘最新偏移与游标并交接 `attempt_token`，新引擎读取账本无缝续传，进度连续不断。
- **爬虫与模型控制台完全解耦复用 + 4 层个性化**：
  - `pixall-engine` 为唯一爬虫执行真源，支持可插拔控制台驱动注册表：内置 `EngineJobsSection` + OpenAPI `/docs` 常驻可用；`mayswind/AriaNg`（MIT，Aria2 RPC 适配器）与 `crawlab-team/crawlab`（BSD-3-Clause，`crawlab-lite` 单机版）按需开关挂载。
  - `pixall-vision` 为模型与数据集真源，深度打标/向量聚类/去重/主动学习复核按需挂接 `Voxel51/fiftyone`（Apache-2.0）。
  - 4 层正交个性化外置配置：① 规则与策略 JSON/YAML/TOML；② 抓取命名模板、并发退避与 `SourceSpec`/`PlatformAdapter` 插件；③ 原生外观与全部外部控制台 URL/启停开关外显可调；④ 口味包 `.zip`、多频道 Profile、外部 OpenAI/VLM 端点与 SHA-256 模型包清单。

### Round 3：Android 16+ / Linux / Windows 分层推理与存储（已锁定）
- **轻轨推理（主包零权重）**：双模式自动切换——单机按需导入量化 ONNX 轻包并复用现有 `.ort` 清单校验底座（充电+空闲批处理）；连通桌面/NAS `pixall-engine` 时优先卸荷打标/提向量至远端，手机仅拉轻量权重与评分。
- **重轨类 `Jev-Vision-0.8B` 职责**：漏斗式复核——全量先走毫秒级 WD14 + 向量 + 轻量评分头初筛；仅高不确定边缘图、新画风冷启动或自定义自然语言准则调用类 JEV 模型读 logit 校准概率。
- **三端加速后端**：自动探测 + 显式可覆写——Linux 独显优先 MIGraphX/Vulkan，Windows 优先 DirectML/Vulkan，Android 16+ 默认 CPU（可选 Vulkan/NNAPI/QNN 实验开关）；无独显自动切换 CPU 或远端 HTTP `worker-gpu`。
- **向量与去重存储**：单机零依赖优先——默认 SQLite + 便携向量索引（随 `portable.marker` 文件夹整体迁移），服务端/NAS 大图库可选切换 PostgreSQL `pgvector`。

### 根本可行性与业界案例调查摘要（已核查，待目标硬件基准实测）
- **可达成边界**：1 万–100 万张本地库秒级检索与精排；冻结特征 + 逻辑回归/Bradley-Terry 个人评分头（CPU 数秒重训）；Android 16+ 端侧量化 `Q4` 多模态模型常驻约 1–1.2 GB RAM。
- **外部库硬限制**：Pixiv API 硬卡 `offset ≤ 5000`、`429` 限流与 Web 盾；采用「`related_illusts` 邻近图扩散 + 时间窗切片 + 低频缩略图蓄水池 + 抖动退避」借道召回，再进本地漏斗精排。
- **向量引擎阈值（768d float32）**：≤10 万张用 `sqlite-vec`（p95 5–10 ms，零依赖）；超 10–20 万张可平滑挂接 `LanceDB`（低内存 p95 4–12 ms）或 `USearch`（内存 HNSW p95 <5 ms）。
- **业界开源先例**：`wajeeh-alam/cliprank`、`space-rock-0/BrickMatch.Ai`、`mlfoundations/open_clip`（`linear_probe.py`）、`Hydrus Network` + `immich-booru-tagger` / `immich-clip-probe`。

### 业务 ↔ 深度学习分层金字塔（L0–L4，由轻到重）

| 层级 | 业务动作 | 深度学习术语 | 代表模型 / 实现 | 运行档位 |
|---|---|---|---|---|
| **L0** | 精确/相似去重、规则过滤、404 墓碑 | 密码学/感知哈希 | `sha256`、`pHash` / `dHash` | 零模型微秒级 |
| **L1** | 个人 0–100 评分、主动挑边缘图提问、多路召回防刷腻 | 线性探测 + 成对排序学习（Bradley-Terry）+ 主动学习 + 探索-利用（MAB） | 冻结特征上的 L2 逻辑回归/Ridge/小 MLP + SM-2 衰减 | 手机/CPU 常驻（几 KB 权重，数秒重训） |
| **L2** | 单机自动吐客观标签与缩略图指纹 | 多标签分类 + 视觉表征嵌入 | 量化 WD14 ONNX、轻量 OpenCLIP / SigLIP | 本机空闲按需挂载 |
| **L3** | 桌面批量精标、相似找图、边缘难例自然语言准则复核 | 大版多标签分类 + 自监督嵌入 + VLM 单步 Logit 校准决策 | WD14 Swin v2/EVA02、Camie-Tagger v2、OpenCLIP/DINOv2、`Jev-Vision-0.8B`（Q4 + `mmproj`） | 桌面 GPU 或安卓 Vulkan（可选重轨） |
| **L4** | 疑难图/小说深度点评与复杂归类 | 远端多模态大模型推理（Remote VLM / LLM API） | 用户自填 OpenAI 兼容端点（复用 `common/ai`） | 按需外发 API（显式确认） |

> 注：YOLO 属目标检测（Object Detection），仅在局部裁剪/漫画文字框检测/局部遮挡等辅助轨按需使用，非口味主干。

### 现有客户端现状、活水重排与内容分级边界（已核清）
- **现有第三方客户端推荐能力**：`PiPixiv`、`Pixeval`、`pixez-flutter`、`Pixiv-Shaft` 均透传 Pixiv 闭源服务端结果，前端仅做硬规则过滤，均无内置机器学习推荐引擎。
- **活水推荐机制（摆脱本地玩具）**：官方接口不接受模型权重或向量；引擎由 L1 高权标签组合、黄金种子画师与 `related_illusts` 邻近图反向生成原生云搜查询，低频预拉元数据与缩略图进候选池，经本地 L1/L2/L3 评分与探索配比排序后推送至客户端「AI 精选流」Tab（点开喜欢再抓原图）。
- **内容分级（成人向插画）兼容矩阵**：L4 商业闭源云端 API 排除出主干（仅限全年龄或私有无审查开源 VLM）；L2/L3 开源动漫标签器（WD14 v3 / Camie-Tagger v2）离线原生覆盖全部分级与细分标签作为绝对主干；OpenCLIP/SigLIP/DINOv2 纯特征编码零拒答作画风互补；`Jev-Vision-0.8B` 离线无封号但须在 M4 实测安全对齐偏移后再定复核上限。

### Round 4：跨平台开放导出格式、便携包细节与三仓契约命名（已锁定）
- **开放导出格式**：一键导出「口味包 `.zip`」（偏好权重 / 频道 / 规则 JSON）；图库元数据支持 `JSONL` / `CSV` / `XMP sidecar`；向量导出 `.npy` / `Parquet`；附带 Hydrus / Booru 标签转换器。
- **外发策略与媒体边界**：零硬编码拦截——外部推理/API 端点、鉴权与外发策略全部由用户配置可调（运行时仅消费可见配置）；本偏好学习、爬虫与打标体系严格聚焦视觉媒体（插画 / 漫画 / 动图），小说业务独立在体系之外。
- **便携包更新与迁移**：桌面端（Linux / Windows）以 `portable.marker` 为单根锚点，更新时原地替换 `app/` 与可选模块，严格保护 `data/`、`library/` 与 `portable.marker`；Android 16+ 支持经 SAF 一键导入/导出同一套便携数据包。
- **三仓命名、协议与契约**：
  - `PiPixiv-pixall`：低侵入薄壳客户端（向上游提补丁保持 `Apache-2.0` 边界）；
  - `pixall-engine`：无头媒体爬虫与库存中枢（内聚 `contracts/openapi.json` 与 `module.json`）；
  - `pixall-vision`：跨端视觉推理与偏好学习（内聚 `preference-schema.json`，零权重入代码仓）；
  - 三仓整体按 `GPL-3.0-or-later` 自由软件路线分发（注：物理拆建远端新仓前须先在 `[[maintained_repos]]` 台账登记）。

---

## 3. 全景架构图

```mermaid
flowchart LR
  subgraph Client["PiPixiv-pixall (Android 16+ / Linux / Win)"]
    UI["单一 Compose MP UI + AI 精选流 Tab"]
    LocalDL["上游内置下载器"]
    OrtLite["现有纯 Kotlin ORT 轻轨校验底座"]
    Marker["portable.marker 根锚点 / SAF 导入导出"]
  end

  subgraph Engine["pixall-engine (无头媒体中枢)"]
    Crawler["多账号池 + 限流退避 + 时间窗/邻近图探针"]
    Pool["缩略图候选蓄水池 + 规则/墓碑锁"]
    Store["SQLite + sqlite-vec (大图库扩展 LanceDB/USearch)"]
    Export["JSONL / CSV / XMP / .npy / Parquet / 口味包"]
  end

  subgraph Vision["pixall-vision (跨端打标与偏好学习)"]
    L0["L0 哈希去重 (sha256 / pHash)"]
    L1["L1 逻辑回归/Bradley-Terry + 主动学习 + 80/15/5 + SM-2"]
    L23["L2/L3 WD14/Camie + OpenCLIP/DINOv2 + Jev-Vision-0.8B 复核"]
    L4["L4 可配置外部端点 (默认按用户配置)"]
  end

  Upstream["Pixiv API / 可选 Booru 公开接口"] --> Crawler
  Crawler --> Pool --> Store
  Store <-->|HTTP / WS + OpenAPI| UI
  UI --> LocalDL
  OrtLite -.单机离线轻标.-> L23
  Pool --> L0 --> L23 --> L1 --> Pool
  L23 -.用户显式配置.-> L4
  Store --> Export
```

---

## 4. 下一步执行路径与待核验项

1. **待真机实测项**：目标 Android 16+ 设备与 Linux AMD / Windows 本机的 WD14、`Jev-Vision-0.8B`（Q4 + `mmproj`）吞吐、内存、Vulkan/MIGraphX/DirectML 兼容性与成人分级样本准确率校准。
2. **待处理在途项**：工作区既有 M1 未提交改动（[handoff-m1-local-dev.md](../handoff-m1-local-dev.md)），待拍板保留提交、独立分支暂存或重切迁出。
3. **拆仓前置**：正式建 `pixall-engine` / `pixall-vision` 独立远端仓前，先完成 `[[maintained_repos]]` 白名单登记。
4. **首期工程主干（定稿后可立即启动）**：
   - `PiPixiv-pixall`：落地 `portable.marker` 路径解析 + 桌面 `Portable.zip` 打包 + 下载器并存切换 + 「AI 精选流」Tab 契约；
   - `pixall-engine`：补齐媒体专属缩略图蓄水池、`related_illusts` 邻近图扩散 + 时间窗切片、开放导出器；
   - `pixall-vision`：定义 `preference-schema.json`、L0/L1 CPU 秒级评分头与主动学习闭环、L2/L3 统一 `InferenceProvider` 探针。
