# PiPixiv × PixAll 产品开发与双端协同路线图（已作废）

- **Status**: Superseded（2026-12-31：已收敛至唯一权威规格 [architecture-and-learning-spec.md](architecture-and-learning-spec.md)，旧 `store` 轨、`edition` 编译开关与 `npm @<scope>` 遗留确认项正式废除）
- **Date**: 2026-12-30
- **Scope**: 历史草案，仅作档案留存。

## 1. 核心定位与「手机 ↔ 电脑」双端分工

围绕单一真源中枢（电脑本机或常开 NAS/Docker 上运行的 `pixall serve`），按设备优势拆分职责，保持主 App 安装包轻巧、手机端省电易用、电脑端发挥大屏与 GPU 算力：

| 端侧 | 核心职责 | 运行条件与同步方式 |
|---|---|---|
| **手机端（Android / iOS，`plus` 轨）** | 碎片时间**看图浏览**（推荐/榜单/画师/库存缩略图）、**轻打标**（自定义标签、频道归属）、**滑卡评分**（喜欢/跳过/软删墓碑）、**一键屏蔽画师/标签**、**一键推送下载任务** | 零重型 GPU 推理；局域网或私有隧道（Tailscale/WireGuard）直连引擎 `/api/v1/*`；离线时动作写入本地 Room 幂等 `sync_outbox`，重连后自动补推同步（仅做轻交互，严守离线可用） |
| **电脑端（Desktop，`plus` 轨 + `pixall` 引擎）** | 大屏**可视化爬虫驾驶舱**、**收藏与库存重型整理**（多维筛选、绝版专区、重复图对比、合目录、XMP 写回、Ugoira 导出）、**偏好模型训练与向量重算**、**本地相似图/以图搜源** | 直连本机或 NAS `pixall serve`；重计算（WD14 打标、OpenCLIP 提向量、偏好头重训）经统一 `InferenceProvider` 调用本地 AMD GPU 或独立 `worker-gpu` |
| **推理节点（可选 `worker-gpu`）** | 专职运行 WD14 v3 客观打标与冻结 OpenCLIP ViT 图像编码器，批量回填标签与向量 | Linux 首选 **MIGraphX EP**（AMD RDNA 3/4 如 `gfx1200`）；Windows 首选 **DirectML EP**；无独显设备走 Remote HTTP；独立依赖组与容器镜像 |

## 2. 仓内现有底座与关键缺口（2026-12-30 快照）

- **已具备的后端契约（`engine/openapi.json` 共 18 条 REST + WS 端点）**：
  - 系统与事件：`GET /api/v1/status`、`GET /api/v1/events`（WebSocket）
  - 账号池：`GET,POST /api/v1/accounts`、`DELETE /api/v1/accounts/{account_id}`
  - 抓取任务：`GET,POST /api/v1/jobs`、`GET /api/v1/jobs/{job_id}`、`pause` / `resume` / `cancel` / `retry` / `pardon`
  - 规则过滤：`GET,POST /api/v1/rules`、`DELETE /api/v1/rules/{rule_id}`、`formats`、`import`、`export`、`reevaluate`
  - 库存与偏好占位：`GET /api/v1/library`、`GET /api/v1/preference`
  - 透传与反代：`GET,POST /upstream/pixiv/{path}`、`GET /pximg/{path}`
- **已具备的 KMP 桥接层（当前零 UI 调用）**：`EngineSettings.kt`（默认 `http://127.0.0.1:4001`）、`EngineApi.kt`、`EngineRepository.kt`。
- **已具备的原生端模型框架**：`native/manga-vision/` 纯 Kotlin + ONNX Runtime（按需下载/导入 `.ort` 与 Core ML 模型，安装包零权重）。
- **待建设的关键模块**：
  - KMP 引擎驾驶舱 UI 与 13 语本地化资源；
  - 手机端轻打标/滑卡 UI 与离线 `sync_outbox` 幂等补推协议；
  - `engine/` 库存多维筛选、统计聚合、批量管理、`sha256`/`pHash` 去重、`creator_id` 改名合目录、XMP 写回与 `pixall monitor` 子命令；
  - `engine/src/pixall/preference/`（统一 `InferenceProvider`、WD14 增量打标、OpenCLIP 冻结嵌入、每频道 `profile_tag_weights` + 轻量评分头、SM-2 衰减复评队列）。

## 3. 四条能力主线设计

### 3.1 可视化爬虫驾驶舱
1. **连接与探测**：地址（默认 `4001`）、Bearer Token、局域网扫码配置、总开关与 `/api/v1/status` 一键探测（后续可按 `edition` 控制开关隔离）。
2. **账号池面板**：展示健康分、脱敏 Token、状态，支持增删与失效告警（联动后续 `pixall monitor`）。
3. **任务队列与实时进度**：可视化新建抓取（画师/标签/榜单/关注/收藏夹），消费 `/api/v1/events` WebSocket 实时显示进度，支持单任务暂停、恢复、取消、重试与特赦 `dead` 文件；作品/画师页支持一键推送至引擎。
4. **规则中心**：黑/白名单增删改、`global`/`account`/`target` 三级作用域、5 格式导入导出与一键回溯重评待下载队列。

### 3.2 收藏与库存可视化整理（电脑为主、手机轻看）
1. **多维筛选画廊**：支持画师 `creator_id`、包含/排除标签、类型、收藏区间、AI 标记、宽高比、文件状态（`pending`/`downloaded`/`failed`/`dead`）与云端状态（`active`/`deleted`）组合筛选排序。
2. **绝版保护与软删墓碑**：单列「云端已删（绝版保留）」专区；软删除保留负样本信号并写页级墓碑锁，自动抓取默认跳过。
3. **目录与元数据治理**：画师目录锚定 `creator_id`，改名自动合目录；批量校验 `sidecar`（`author_profile.json` + `works_metadata.json`）并可选写回 XMP/EXIF。
4. **去重与子集导出**：基于 `sha256`（精确）与 `pHash`（相似换 ID 重传）分组对比，保留高分辨率版并对其余写墓碑锁；支持筛选子集导出 JSON/CSV 元数据。

### 3.3 手机轻打标与离线同步契约
1. **轻交互界面**：看图与滑卡模式提供「喜欢 / 跳过 / 软删墓碑 / 快速贴标签 / 拉黑画师或标签 / 推原图下载」，零额外重计算。
2. **幂等事件流（待补充 `/api/v1/feedback` 与 `/api/v1/tags`）**：每条打标/评分事件携带客户端生成的 `event_id`（UUID）、`channel_id`、`post_id` / `page`、`action` 与时间戳；手机端弱网/离线暂存本地 Room `sync_outbox`，重连后按批次幂等提交，电脑端训练任务消费聚合事件。
3. **私有联通安全**：引擎 `server` 角色强制 Bearer Token 鉴权（`PIXALL_API_TOKEN`），跨网统一走用户私有隧道（Tailscale / WireGuard 等），零公网裸露。

### 3.4 模型与硬件加速四层架构（主包零权重）
1. **L0 确定性层（零模型）**：`sha256` / `pHash` 去重、`sidecar` 标签索引、机械规则、`404` 绝版标记。
2. **L1 既有复用与外部 LLM**：漫画文字检测与 OCR 复用 `native/manga-vision/`（`PiPixiv-Models` 独立发包）；小说翻译与评语提炼标签走可配置 OpenAI 兼容 HTTP 端点（Ollama / llama.cpp / 云端 API）。
3. **L2 本地打标与偏好训练（`engine/src/pixall/preference/`）**：
   - **WD14 v3 ONNX**：全局共享，新入库增量运行一次并缓存客观标签；
   - **OpenCLIP ViT ONNX**：冻结主干提取向量，存 SQLite 或 PostgreSQL `pgvector`，支撑电脑端以图找图与画风/构图相似聚类；
   - **个人偏好评分头**：每频道独立维护 `profile_tag_weights` + 轻量线性/MLP 评分头（CPU 秒级重训），消费手机与电脑汇总的打标/滑卡/墓碑样本，配 SM-2 衰减复评队列，分数实时回传手机端推荐排序。
4. **L3 统一 `InferenceProvider` 加速矩阵**（详见 `engine/.trellis/research/amd-rocm-inference.md`）：
   - 接口方法：`tag_image` / `embed_image` / `score_thumb` / `health`；
   - Linux（含 WSL2）：**MIGraphX EP**（AMD 主线优化 RDNA 3/4 如 `gfx1200`）；
   - Windows：**DirectML EP**（DirectX 12 即插即用）；
   - 跨机/无独显：**Remote HTTP `worker-gpu`**（队列暂存、在线批量回填）；
   - 兜底：`CPUExecutionProvider`（仅跑标签权重与轻量评分头）。

## 4. 分阶段交付里程碑（每步独立验收闭环）

| 阶段 | 核心交付 | 验收门槛 |
|---|---|---|
| **M0 非业务稳态底座** | CI / 门禁 / 安全扫描 / `actionlint` / 行尾 / `ruff format` / `upstream-sync` / `nightly` / 发布演练 | 全部远端 CI 与四端演练跑绿，开放 PR 清零 |
| **M1 引擎驾驶舱 MVP** | KMP 接通现有 18 条 `/api/v1/*`：设置探测、账号池列表、任务新建与 WS 实时进度（暂停/恢复/取消/重试/特赦）、规则管理与回溯重评 | 13 语校验通过、离线截图审核通过、连真实 `pixall serve` 端到端跑通 |
| **M2 收藏整理与手机轻打标闭环** | 扩充 `/api/v1/library` 多维筛选/统计/批量操作 + 新增 `/api/v1/feedback` 幂等事件与手机 `sync_outbox` + 作品一键屏蔽同步（`#2`）+ 绝版专区 + `creator_id` 改名合目录与 XMP 写回（`#12`）+ `sha256`/`pHash` 去重 | 手机断网打标重连自动幂等入库；电脑多维筛选、去重墓碑锁与合目录单测/集成通过 |
| **M3 桌面效率与媒体精工** | 桌面多标签页（`#1`）、Ugoira 精确帧延迟导出 GIF/WebP/MP4（`#5`）、以图反搜级联（`#4`，复用 `PicImageSearch`） | 各功能单测与端到端导出/检索验收通过 |
| **M4 模型、训练与找图** | 落地 `engine/src/pixall/preference/inference/` + WD14 增量打标 + 频道标签权重与轻量评分头秒级重训 + 滑卡门控/SM-2 复评 + OpenCLIP 相似找图 + AMD MIGraphX / DirectML `worker-gpu` | 本机真机探针核验通过、重型权重零入主包、手机端可读最新偏好排序 |
| **M5 分发与商店合规（按需）** | 拍板 `store` 独立品牌名/包名与 npm `@<scope>`、`web/` 隐私政策与支持页、`edition` 开关、SDK OIDC 自动发布 | `verifyFossDependencies` 与 16 KB ELF 页对齐门禁通过 |

## 5. 待后续阶段启动前确认项

- **M1 启动时**：确认连接方式默认为「桌面本机 / 局域网 `pixall serve`」，以及是否同时推进 `edition` 编译开关隔离 `pure` 与 `plus`。
- **M4 启动前**：在本机执行 ROCm/MIGraphX 或 Windows DirectML 环境探针，核实 `onnxruntime` wheel 与目标模型下载源。
- **M5 启动前**：拍板 `store` 轨独立品牌名、`applicationId` / `bundleID` 与 npm `@<scope>`。
