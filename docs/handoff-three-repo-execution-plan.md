# 三仓解耦与视觉媒体偏好学习实施计划（下会话交接文档）

> 生成时间：2026-12-30（2026-12-31 已更新状态）
> **最新实时断点**：[docs/goal-execution-log.md](goal-execution-log.md)（已完成 3 轮 `/grill-me`、权威 RFC 修订、`product-roadmap.md` 标 `Superseded`、契约 v1.1 同步、`AiCuratedFeedScreen` `FileKit` `.zip` 与 13 语、`PiPixiv/engine/` 重复目录清理、Python 单测与双引擎局域网往返联调；后台运行 `task-176` Gradle 三段构建与 `task-199` 两 Python 仓推送）
> 权威规格：[docs/rfcs/architecture-and-learning-spec.md](rfcs/architecture-and-learning-spec.md)（`Status: Accepted`）
> 前序快照：[docs/handoff-architecture-strategy.md](handoff-architecture-strategy.md)（已完成 `/grill-me` 四轮对齐，以 Accepted RFC 为准）
> 在途代码：[docs/handoff-m1-local-dev.md](handoff-m1-local-dev.md)（工作区 M1 未提交改动原样保留，未纳入本次提交）

---

## 1. 当前边界与硬红线

1. **目标平台**：仅 **Android 16 (API 36)+ / Linux / Windows**（iOS 与 macOS 彻底剔除）。
2. **媒体范围**：`pixall-engine` 与 `pixall-vision` 严格聚焦**视觉媒体（插画 / 漫画 / 动图）**；小说业务独立在体系之外（`PiPixiv` 上游既有小说能力原样保留）。
3. **自由软件路线**：全线 `GPL-3.0-or-later`（`PiPixiv-pixall` 对上游提补丁保持 `Apache-2.0` 边界）；废除笛卡尔矩阵、`store` 商业商店硬锁轨与 `plus-embedded` 实验分支。
4. **零硬编码外发策略**：外部推理/API 端点、鉴权与外发规则全部由用户可见配置驱动。
5. **零权重入代码仓**：所有模型权重（`.ort` / `.gguf` / 词表）均通过清单 SHA-256 校验按需下载或离线导入。
6. **在途保护与仓群白名单**：本仓原有 M1 改动已与阶段 E 改动合并共存于工作区（当前 24 改 + 13 组未追踪）；`pixall-engine` / `pixall-vision` 已创建于 `jiozhaoyue-own/` 并登记入主机 `[[maintained_repos]]` 台账（`ENG-REPO-03`，待提交推送）。

---

## 2. 三仓物理拆分与契约映射

| 仓库名 | 职责边界 | 核心契约真源 | 迁入/来源 |
|---|---|---|---|
| **`PiPixiv-pixall`** | 低侵入薄壳客户端：单一 Compose MP UI + AI 精选流 Tab + 上游内置下载器与引擎下载器并存切换 + 复用纯 Kotlin ORT 轻轨底座 + `portable.marker` / SAF 导入导出 | 消费 `openapi.json`、`module.json`、`preference-schema.json` | 基于当前 `darriousliu/PiPixiv` Fork（继续保持上游低侵入补丁边界） |
| **`pixall-engine`** | 无头视觉媒体爬虫与库存中枢：多账号池、限流退避、`related_illusts` 图扩散 + 时间窗切片、缩略图候选蓄水池、规则/软删墓碑锁、SQLite + `sqlite-vec`（大图库可扩展 `LanceDB` / `USearch`）、开放导出器 | `contracts/openapi.json`、`contracts/module.json` | 从当前仓 `engine/` 剥离（仅保留视觉媒体相关模块，排除小说耦合） |
| **`pixall-vision`** | 跨端视觉推理与偏好学习：L0 哈希去重、L1 逻辑回归/Bradley-Terry + 主动学习 + 80/15/5 探索 + SM-2 衰减、L2/L3 WD14/Camie + OpenCLIP/DINOv2 + `Jev-Vision-0.8B` 复核、L4 可配置外部端点适配 | `contracts/preference-schema.json` | 新建独立模块仓（对齐现有 `engine/src/pixall/preference/` 雏形并按 `InferenceProvider` 统一） |

---

## 3. 分阶段实施路线图（供下会话直接执行）

### P0：白名单登记、M1 处置与契约冻结
1. 向用户确认两项开工前置：
   - 既有 M1 未提交改动（`EngineSettingScreen` 等）是直接提交入 `PiPixiv-pixall` 作为桥接起点，还是单独切分支暂存重切；
   - `pixall-engine` 与 `pixall-vision` 的本地归属目录与远端仓地址，登记入主机 `[[maintained_repos]]` 台账。
2. 冻结三份跨仓 JSON 契约真源：
   - `contracts/openapi.json`（补齐缩略图蓄水池、AI 精选流分页、幂等 `feedback` 事件、导出触发端点）；
   - `contracts/module.json`（`pixall-engine` / `pixall-vision` 便携模块描述与版本兼容性校验）；
   - `contracts/preference-schema.json`（统一口味包 `.zip`、多频道 Profile 预设、单条反馈事件、标签权重与撤销日志格式）。
3. **验收**：三份契约 JSON Schema 校验通过，漂移检测脚本接入 CI。

### P1：`PiPixiv-pixall` 便携包、下载器并存与 AI 精选流 MVP
1. 落地桌面 `portable.marker` 根锚点解析（环境变量 → 程序同级 / `AppImage` 包外同级 → 系统标准目录），补做 Linux/Windows `Portable.zip` 打包（更新流程严格保护 `data/`、`library/` 与 `portable.marker`）。
2. Android 16+ 补充 SAF 一键导入/导出同一套便携数据包（配置、频道权重、规则、墓碑）。
3. 在薄壳中挂接「内置下载器 / 引擎下载器」并存切换开关，新增「AI 精选流」Tab（支持可隐藏单手极简反馈、隐式停留/划走弱信号采集开关、单条撤销、独立「专注滑卡」排雷模式、多频道切换与出厂通用预设）。
4. 同步全部 13 种语言资源并跑 `python3 scripts/check_localizations.py`；桌面便携包与 UI 改动走离线预览/截图审校。
5. **验收**：Windows/Linux 便携文件夹整目录移动后数据零丢失、零散落系统目录；Android 16+ 离线滑卡写入 `sync_outbox`，重连幂等补推通过。

### P2：`pixall-engine` 媒体中枢与开放导出器
1. 梳理并剥离当前 `engine/` 为独立 `pixall-engine` 仓（清理非视觉媒体耦合，保持 `GPL-3.0-or-later`）。
2. 落地两路绕过 `offset=5000` 的外部召回探针：`related_illusts` BFS/DFS 邻近图扩散（带 SQLite 已访问缓存）+ `sort=date_desc` 时间窗切片（`end_date` 回滚），配固定间隔与抖动指数退避防 `429`。
3. 落地「缩略图候选蓄水池」（先抓元数据与缩略图进候选池，达高分或点开再抓原图）。
4. 完善精确/相似去重（`sha256` / `pHash`）、三级渐进负反馈与墓碑锁（均支持撤销）、`creator_id` 改名合目录、绝版（云端 404）保留专区。
5. 落地 SQLite + `sqlite-vec`（≤10 万张默认）与可选 `LanceDB` / `USearch` 扩展接口。
6. 落地分层开放导出器：「口味包 `.zip`」、元数据 `JSONL` / `CSV` / `XMP sidecar`、向量 `.npy` / `Parquet`、Hydrus / Booru 标签转换器。
7. **验收**：脱离客户端可独立运行 CLI/Server/OpenAPI 闭环；单测覆盖限流退避、时间窗切片、去重墓碑锁与导出对账。

### P3：`pixall-vision` 分层推理与偏好学习闭环
1. 落地 **L0**（`sha256` / `pHash`）与 **L1**（冻结特征上的 L2 逻辑回归 / Ridge / Bradley-Terry 成对排序头、不确定性主动学习采样、80/15/5 可调探索配比 + SM-2 衰减复评、混合冷启动导入收藏/关注与可选 20 张二选一校准）。
2. 落地统一 `InferenceProvider` 与 **L2/L3** 硬件后端自动探测（Linux 优先 MIGraphX/Vulkan、Windows 优先 DirectML/Vulkan、Android 16+ 默认 CPU 可选 Vulkan/NNAPI/QNN 实验开关、无独显自动切换 CPU 或远端 HTTP `worker-gpu`）。
3. 集成 WD14 v3 / Camie-Tagger v2（主干离线客观打标）+ OpenCLIP / SigLIP / DINOv2（冻结向量），复用 `PiPixiv` `.ort` 清单校验格式产出独立模块包。
4. 接入重轨 `Jev-Vision-0.8B`（Q4 + `mmproj`）漏斗式边缘难例复核适配器与 **L4** 用户可配置 OpenAI 兼容端点适配器（零硬编码拦截）。
5. **验收（真机基准探针）**：在目标 Android 16+ 设备与 Linux AMD / Windows 本机实测 WD14、`Jev-Vision-0.8B` 吞吐、RAM/VRAM、冷启动耗时与分级样本准确率校准，按实测修正默认阈值后再发正式模块包。

---

## 4. 未核验 / 待实测项清单

- 目标本机实测性能：WD14 v3、Camie-Tagger v2、`Jev-Vision-0.8B`（Q4 + `mmproj`）与 `sqlite-vec`/`LanceDB`/`USearch` 在你真实设备上的吞吐、内存与延迟（当前 RFC 数值属 `search_web` 社区区间）。
- `Jev-Vision-0.8B` 对极端内容分级的置信度偏移与拒判率，须在 P3 用真实样本集验证后再定其复核上限。
- `Pixiv` 单账号实际 `429` 阈值与 `related_illusts` 召回质量，须在 P2 低频实测标定默认间隔。
- 工作区 `PiPixiv` 既有 M1 未提交改动与阶段 E 新增/修改当前共存于工作区（24 个已改文件、13 组未追踪目录/文件，`git diff --check` 干净，待阶段 E/F 验收后统一提交）。
- 本机无 Android SDK（`ANDROID_HOME` / `ANDROID_SDK_ROOT` 均为空、无 `local.properties`），P1 Android 16+ APK 构建需走 CI 或先补齐 SDK。
- `desktopApp/build/compose/binaries/main/app/PiPixiv` 已存在，`:desktopApp:createPortableZip` 与便携目录整目录移动运行尚未执行。
- `PiPixiv/engine/` 与 `pixall-engine` 对比零独有文件（仅存已迁出目录），但 `engine/`、`.github/workflows/engine-ci.yml`、`.github/workflows/engine-release.yml` 与 `scripts/ecosystem_radar.py:143` 尚未清理。
- `pixall-engine` 与 `pixall-vision` 均尚无任何 Git 提交（`NO_COMMITS`），`PiPixiv/.trellis/` 与 `pixall-vision/.trellis/` 尚未初始化。

---

## 5. 下会话接手第一条可执行动作

1. 直接读 [docs/goal-execution-log.md](goal-execution-log.md) §4 恢复清单，不再重问已锁定项。
2. `task-75` 与 `task-264` 均已 `BUILD SUCCESSFUL`（无需重跑），直接推进：
   - 在 `AiCuratedFeedScreen.kt` 复用 `FileKit`（参考 `AppDataScreen.kt`）与 `TastePackCodec` 补齐便携口味包 `.zip` 一键导入导出；
   - 删除 `PiPixiv/engine/`、`.github/workflows/engine-ci.yml`、`.github/workflows/engine-release.yml` 并清理 `scripts/ecosystem_radar.py:143` 与 `kmp-fast-ci.yml:55-62`；
   - 分离运行 `./gradlew -p build-logic test` 与 `./gradlew :desktopApp:createPortableZip`（不混 `-PcomposePreview=true`）；
   - 实起 `pixall-engine`（`:4001`）与 `pixall-vision`（`:4002`）完成局域网 OpenAPI `/docs` + Bearer 鉴权 + 口味包互通联调；
   - 四仓提交推送并核对本地与远端 SHA 一致（`cross-ops-repo` 仅暂存 `hosts/cachyos-xt9060/jiozhaoyue.toml` 增量）。
