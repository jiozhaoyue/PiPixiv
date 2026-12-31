# PiPixiv × PixAll 全量实施进度台账

- **状态**：PAUSED_AT_CONTEXT_LIMIT（2026-12-31T14:22：三仓 v1.1 契约代码均已验绿——`pixall-engine` `3e81fd2`、`pixall-vision` `541dea9` 已推且 `LOCAL == REMOTE`；`PiPixiv` `task-199` `:common:data:jvmTest :common:datasource-remote:compileKotlinJvm :common:repository:jvmTest -PcomposePreview=true` `BUILD SUCCESSFUL in 48s`，待提交推送 `origin/master`）
- **启动时间**：2026-12-30T20:01+08:00
- **最新更新时间**：2026-12-31T14:22+08:00
- **当前子项**：提交推送 `PiPixiv` v1.1 契约改动后于 300k 上下文上限交接；后续待办见 §7。
- **授权依据**：2026-12-31 三轮 `/grill-me` 定稿与 Phase 1 + Phase 2 连续执行批准
- **权威规格**：[architecture-and-learning-spec.md](rfcs/architecture-and-learning-spec.md)（`Status: Accepted`，`product-roadmap.md` 已标 `Superseded`）

## 1. 环境与基线核实结论

- `PiPixiv` 本地路径：`/home/jiozhaoyue/Repo/Github-repo/jiozhaoyue-fork/PiPixiv`（`origin=jiozhaoyue/PiPixiv`，`upstream=darriousliu/PiPixiv`，`HEAD=1c01b30a`）。
- 工作区在途 M1 改动：13 个已改文件 + 18 个新增文件（`feature/setting/.../engine/` + 13 语 `engine_cockpit.xml` + `docs/handoff-m1-local-dev.md`）。
- `gh auth status`：已登录 `jiozhaoyue`（具备 `repo`、`workflow`、`delete_repo`）。
- 端口 `4001` 空闲（`ss -tlnp` 实测未占用）。
- 本机工具：`uv`、`python3 3.14.10`、`java 21`（Gradle Toolchain 25）、`node`、`pnpm`、`docker`、`gh`、`git`、`/opt/rocm/bin/rocminfo`、`/usr/bin/vulkaninfo`。
- 已知环境限制：本机无 Android SDK（`handoff-m1-local-dev.md:80`），Android 侧需以 Kotlin/JVM 编译与共享单测闭环验证，并如实标注 APK 打包待 SDK/CI。
- `cross-ops-repo/hosts/cachyos-xt9060/jiozhaoyue.toml` 存在其他会话未提交改动，修改前须先 diff 保留原样。

## 2. 计划与验收节点

- [x] **阶段 A（白名单与建仓）**：已更新 `hosts/cachyos-xt9060/jiozhaoyue.toml`（`tomllib` 校验 `repos=76`, `groups=['st-ecosystem', 'tavern-authoring', 'pixiv-ecosystem']`），已创建私有远端仓 `jiozhaoyue/pixall-engine`、`jiozhaoyue/pixall-vision` 并本地初始化于 `jiozhaoyue-own/`（无冲突零嵌套）。
- [x] **阶段 B（契约冻结）**：已冻结 `contracts/preference-schema.json`、`contracts/module.json`、`contracts/openapi.json` 并同步至三仓。
- [x] **阶段 C（`pixall-engine` 全量）**：剥离小说耦合（纯视觉媒体），新增 `0002_visual_hub` Alembic 迁移（往返验证通过）、`related_bfs`/`related_dfs` 与 `tag_time_slice`（429 抖动退避）、蓄水池、去重/墓碑/合目录/开放导出器、`VectorIndex`、`vision_bridge`、LAN `/docs` + Bearer 鉴权、`portable.marker` 解析。实测：`ruff check` 全绿、`check_openapi_sync.py` 通过、`pytest` 112 passed / 2 skipped（`psycopg`/`pymysql` 可选依赖未装）。
- [x] **阶段 D（`pixall-vision` 全量）**：L0–L4 全层 + `worker-gpu` LAN Swagger 服务 + 口味包 SHA-256 `.zip` + 清单防穿越校验。实测：`ruff check` 全绿、`pytest` 6 passed；`probe` 检测到本机 Linux x86_64 存在 ROCm/Vulkan CLI。
- [~] **阶段 E（`PiPixiv` Fork 全面改造）**：编译报错已清零，`task-75`（5 模块）与 `task-264`（`:common:repository` + `:composeApp`）均已 `BUILD SUCCESSFUL`，待补余项。
  - [x] 保留并合入 M1 引擎驾驶舱（接入 `/api/v1/ws/events` 实时进度、`PictureScreen` 推引擎下载、局域网地址/令牌外显可调与内置 Swagger 入口）；
  - [x] 修复 `task-307` 全部编译报错与警告（`feature/picture/build.gradle.kts`、`PictureScreen.kt`、`PictureViewModel.kt`、`AiCuratedFeedScreen.kt`、`AiCuratedFeedViewModel.kt`、`EngineConnectionSection.kt`、`EngineJobsSection.kt`、`LocalPreferenceEngine.kt`），`task-75` 通过 `check_localizations.py`（13 Compose 语言 / 1,237 键、13 iOS 语言 / 3 键）及 5 模块 JVM 单测（`BUILD SUCCESSFUL in 1m 49s`）；
  - [x] 将 `PortablePaths` 接入桌面 `composeApp/src/jvmMain/kotlin/com/mrl/pixiv/di/Initialization.jvm.kt` 的 `resolveDesktopMMKVRootDir()` 并补 `InitializationJvmTest.kt` 单测；
  - [x] 将 `common/repository/src/commonMain/kotlin/com/mrl/pixiv/common/repository/di/RepositoryModule.kt` 的 `localPreferenceEngine()` 接入 `mmkvOwner("pixiv.preference")` 持久化；`task-264`（`:common:repository:jvmTest :composeApp:jvmTest -PcomposePreview=true --no-daemon`）实测 **`BUILD SUCCESSFUL in 2m 15s`**（278 actionable tasks: 151 executed, 127 up-to-date）；
  - [x] 补齐 `AiCuratedFeedScreen.kt` 复用 `FileKit`（参考 `AppDataScreen.kt`）与 `TastePackCodec` 的口味包 `.zip` 一键导入导出（兼容 Android 16+ SAF 与桌面对话框），并将 snackbar 英文短句全部对齐 13 语（`check_localizations.py`：13 Compose 语言 / 1,244 键、13 iOS 语言 / 3 键）；
  - [x] 清理已拆分到 `pixall-engine` 的旧 `PiPixiv/engine/`（复核零独有非小说源文件，`git rm` + `gio trash`）、`.github/workflows/engine-ci.yml`、`.github/workflows/engine-release.yml`、`scripts/ecosystem_radar.py:143`、`kmp-fast-ci.yml:55-62` 并于 `docs/non-business-hardening.md` 顶部补充拆仓注记；
  - [x] 13 语 `engine_cockpit.xml` 已增 27 + 7 个键并通过 `check_localizations.py` 与 `test_ecosystem_radar`（3/3 OK）。
- [~] **阶段 F（全链路验收与收口）**：
  - `agent-ssot`（`~/.local/share/chezmoi`）：**已完成**（`2aa4745a` / `9f99fb81`）；
  - `pixall-engine`：**已完成推送** `origin/main` `a7ee708a4473075b155b94610313efda28ecc62d`（`LOCAL == REMOTE`，328 文件；`ruff` 通过、OpenAPI 零漂移、`pytest` 112 passed / 2 skipped）；
  - `pixall-vision`：**已完成推送** `origin/main` `fe36674c50a2d5e900976bb8f92e14e95ca45d50`（`LOCAL == REMOTE`，24 文件；`ruff` 通过、`pytest` 6 passed）；
  - 局域网双引擎实起联调：**已完成**（`4001` 与 `4002` `/docs` `/redoc` `/openapi.json` 免鉴权 200；`/api/v1/status` 与 `/api/v1/health` 未鉴权 401 / Bearer 200；反馈幂等去重 `accepted=0, duplicates=2`；L1 训练与跨引擎 `.zip` 口味包双向往返 `1000 -> 1000` 字节通过；`pixall-engine` 零临时库残留）；
  - `PiPixiv`：`:build-logic:test`（26s）与 `:feature:setting:jvmTest -PcomposePreview=true`（1m30s）均已 **`BUILD SUCCESSFUL`**；后台 `task-176` 正在完成第 3 段 `:desktopApp:createDistributable :desktopApp:createPortableZip`，完成后提交推送 `origin/master` 并校验远端 SHA；
  - 待后续处理或环境缺口：`cross-ops-repo` 本机路径未登记在白名单当前探测目录（待后续确认或手工提交 `hosts/cachyos-xt9060/jiozhaoyue.toml` 增量）；本机无 Android SDK；真机 GPU/模型权重基准未实测；`pixall-engine` `psycopg`/`pymysql` 2 项测试跳过；`PiPixiv/.trellis/` 与 `pixall-vision/.trellis/` 未初始化。

## 3. 证据与变更记录

### 3.1 `task-75` Gradle 验证结果（2026-12-30T20:35+08:00，exit code 0）
- 完整日志：`steps/75/output.txt`（运行 `pipixiv-gradle-verify-2.service`，耗时 1m 49s，内存峰值 5.3G）。
- **已全部通过**：
  - `python3 -B scripts/check_localizations.py`：`Localization checks passed: 13 Compose locales, 1237 translatable keys; 13 iOS locales, 3 keys; language picker matches.`
  - `./gradlew :common:core:jvmTest :common:data:jvmTest :common:repository:jvmTest :feature:setting:jvmTest :feature:picture:jvmTest -PcomposePreview=true --no-daemon`：`BUILD SUCCESSFUL in 1m 49s`（176 actionable tasks: 51 executed, 125 up-to-date）。
- **既有非阻断提示**（来自 `feature/setting`）：`UpdatePromptHost.kt:55`、`AppDataScreen.kt:90` `TimeZone.currentSystemDefault` 弃用；`EngineConnectionSection.kt:149,151` `VisualTransformation`/`PasswordVisualTransformation` 弃用；`SignOutConfirmationTest.kt:90,91` 未使用返回值 warning。

### 3.2 `agent-ssot`（`~/.local/share/chezmoi`）收口结果（2026-12-30T20:44+08:00）
- 接通上个会话 `50cf1e3d` 断点（`context-no-autocompact` 改造，在 `step 466` 被 `transcript-estimate` 硬停线中断连刷 `ERROR_MESSAGE` 160 条）。
- 落盘 3 项治本控制点：`L0-AUTH-03` 同工作区最近 1 个非当前会话 `transcript*.jsonl` 只读豁免（含旧会话缺 `lastCwd` 头部 64KB 校验兜底）、`env-probe.mjs` 两处 `hard_stop` 增加 `contextHardStopNotified` 单次去重、`context-guard.mjs` 将 `transcript-estimate` 封顶 `persist_gate` 去误锁并止跳 repeat badge。
- `just sync && just check` 全量通过：`hook-tests` 891、`agent-gate --self-test` 81+6、`test-env-probe` 33、`test-context-guard` 9/9、`hook-compat` 13、`windows-deploy` 66、`runtime-discovery` 44、`frontend-deps` 6、`wb-account-sync` 8、`promptfoo` 6/6、`audit-rules` 18/18（`23868 B <= 24,000 B`）、`rulesync doctor` 0 error、`gitleaks` 0 leaks。
- 已精确提交 16 个文件并推送 `origin/main`（排除无关 `knowledge/tavern/targets.json` 与未追踪桌面配置文件）：`LOCAL=2aa4745a5b27eb1be3cd156f9957b9cd23b1d398` == `REMOTE=2aa4745a5b27eb1be3cd156f9957b9cd23b1d398`。

### 3.3 四仓未提交现状（核对见下方恢复命令）
- `PiPixiv`（`HEAD=1c01b30a4aa3f959cbaf03b710415faf14db15ca`，24 改 + 13 组未追踪，`git diff --check` 干净）：含原有 M1 改动 + 阶段 E 编译修复 + `PortablePaths`/`MMKV` 接线 + `docs/goal-execution-log.md`；`engine/` 与旧 `engine-ci.yml`/`engine-release.yml` 仍在。
- `pixall-engine`（`/home/jiozhaoyue/Repo/Github-repo/jiozhaoyue-own/pixall-engine`，`origin=https://github.com/jiozhaoyue/pixall-engine.git` 私有，`NO_COMMITS`）：前序已验绿，未提交推送。
- `pixall-vision`（`/home/jiozhaoyue/Repo/Github-repo/jiozhaoyue-own/pixall-vision`，`origin=https://github.com/jiozhaoyue/pixall-vision.git` 私有，`NO_COMMITS`）：前序已验绿，未提交推送。
- `cross-ops-repo`：`hosts/cachyos-xt9060/jiozhaoyue.toml` 已加 `pixiv-ecosystem` 仓群与两仓 `[[maintained_repos]]`（未提交，且该仓存在其他会话在途改动）。

## 4. 下会话恢复清单（严格按顺序）

1. **直接补齐口味包 `.zip` 导入导出（`task-75` 与 `task-264` 均已通过，无需重跑）**：
   - 在 `feature/setting/src/commonMain/kotlin/com/mrl/pixiv/setting/curated/AiCuratedFeedScreen.kt` 复用 `AppDataScreen.kt` 已有的 `rememberFileSaverLauncher` / `rememberFilePickerLauncher`（`FileKit`）与 `TastePackCodec.encodeZipBytes` / `decodeZipBytes`（文案复用 `RStrings.export_data` / `RStrings.import_data`）。
2. **清理 `PiPixiv` 残留重复代码与文档**：
   - 已 `diff -rq` 实测 `PiPixiv/engine/` 相对 `pixall-engine` 零独有文件；删除 `PiPixiv/engine/`、`.github/workflows/engine-ci.yml`、`.github/workflows/engine-release.yml`。
   - 清理 `scripts/ecosystem_radar.py:143`、`kmp-fast-ci.yml:55-62` 与 `docs/non-business-hardening.md` 中旧 `engine/` 引用（`nightly.yml` 与 `workflows-lint.yml` 已提前清理）。
3. **分离验证构建门禁与桌面便携包（不混 `-PcomposePreview=true`）**：
   - `./gradlew -p build-logic test`
   - `./gradlew :desktopApp:createPortableZip`（`desktopApp/build/compose/binaries/main/app/PiPixiv` 已存在，可直接打包；若改动过代码则连带重跑 `:desktopApp:createDistributable :desktopApp:createPortableZip`）。
   - 解压启动便携包产物实测整目录移动与 `portable.marker` → `<root>/data/mmkv` 锚点行为。
4. **双引擎实起局域网联调（验证 FastAPI `/docs`）**：
   - `pixall-engine`：`PIXALL_TOKEN_KEY=<key> PIXALL_API_TOKEN=<tok> uv run pixall serve --lan --port 4001`
   - `pixall-vision`：`PIXALL_VISION_API_TOKEN=<tok> uv run pixall-vision serve --lan --port 4002`
   - 实测：`/docs` `/redoc` `/openapi.json` 免鉴权可达；`/api/v1/*` 无令牌返回 `401`、带 Bearer 返回 `200`；`POST /api/v1/feedback` → `/preference/train` → `/feed` → 口味包 `.zip` 导出导入与 `PiPixiv` `EngineRepository` / `TastePackCodec` 闭环。
5. **四仓提交推送与 SHA 对账**：
   - `pixall-engine`（`main` → `origin`）、`pixall-vision`（`main` → `origin`）、`PiPixiv`（`master` → `origin`）。
   - `cross-ops-repo` 仅暂存提交 `hosts/cachyos-xt9060/jiozhaoyue.toml` 增量（保留该仓其余未提交改动）。
   - 逐仓校验本地与远端 `HEAD` SHA 一致。
6. **补齐三仓 `.trellis/` 记忆结构**：
   - 实测 `ENGINE_TRELLIS=YES`、`PIPIXIV_TRELLIS=NO`、`VISION_TRELLIS=NO`，按需初始化后同步。

## 5. 已知未完成 / 缺口 / 未实测项

- `PiPixiv`、`pixall-engine`、`pixall-vision`、`cross-ops-repo` 均**尚未提交推送**。
- `PiPixiv/engine/` 与 `engine-ci.yml`/`engine-release.yml` 及 `scripts/ecosystem_radar.py:143` **尚未清理**。
- `AiCuratedFeedScreen.kt` 尚未挂接 `FileKit` 口味包 `.zip` 导入导出入口（Android 16+ SAF + 桌面共用）。
- 局域网双引擎实起联调与 `PiPixiv` 互通闭环**尚未实测**。
- `:build-logic:test`、`:desktopApp:createPortableZip` 与便携包启动**尚未执行**。
- 本机无 Android SDK（`ANDROID_HOME`/`ANDROID_SDK_ROOT` 均为空、无 `local.properties`；APK 构建需 CI 或 SDK）。
- GPU 权重与向量库未安装实测：`onnxruntime-rocm`、`pillow`、`sqlite-vec`、`Jev-Vision-0.8B` 未下载跑基准；`pixall-engine` 可选 `psycopg`/`pymysql` 跳过 2 项。
- `PiPixiv` `AiCuratedFeedScreen.kt:95-100` snackbar 当前仍为硬编码英文短句（待顺手对齐 13 语）。
- `agent-ssot`（已推送 `2aa4745`）：`zcode` 自动压缩配置键待 schema 验证；`knowledge/tavern/targets.json` 与未追踪桌面配置文件按原状保留未提交。

## 6. 精确变更清单锚点（截至交接时刻）

- `PiPixiv`（`HEAD=1c01b30a4aa3f959cbaf03b710415faf14db15ca`，24 改 + 13 组未追踪）：
  - 修改：`.github/workflows/{nightly,workflows-lint}.yml`、`common/core/.../router/{Navigation,NavigationManager,NavigationRecord,NavigationSerializationTest}.kt`、`common/data/.../engine/{EngineModels,EngineModelsTest}.kt`、`common/datasource-remote/.../EngineApi.kt`、`common/repository/build.gradle.kts`、`common/repository/.../{EngineRepository,EngineRepositoryTest,di/RepositoryModule}.kt`、`composeApp/.../{Navigation3MainGraph.kt,di/Initialization.jvm.kt,di/InitializationJvmTest.kt}`、`desktopApp/build.gradle.kts`、`docs/handoff-three-repo-execution-plan.md`、`feature/picture/{build.gradle.kts,src/.../PictureScreen.kt,src/.../PictureViewModel.kt}`、`feature/setting/.../{SettingScreen,SettingAdaptiveLayoutTest}.kt`、`gradle/libs.versions.toml`。
  - 新增：`common/core/.../portable/`、`common/data/.../preference/`、`common/repository/.../{crawler,preference}/`（含 `androidJvmMain`/`iosMain`/`commonTest`）、`contracts/`、`docs/goal-execution-log.md`、`docs/handoff-m1-local-dev.md`、`feature/setting/.../{curated,engine}/`、13 语 `lib_strings/.../values*/engine_cockpit.xml`。
- `pixall-engine`（`main` 无提交，`NO_COMMITS`）：完整视觉中枢已验绿（`112 passed, 2 skipped`、`ruff` 全绿、`check_openapi_sync.py` 通过）。
- `pixall-vision`（`main` 无提交，`NO_COMMITS`）：完整 L0–L4 视觉推理与 `worker-gpu` 服务已验绿（`6 passed`、`ruff` 全绿）。
- `agent-ssot`（`~/.local/share/chezmoi`）：已提交推送 `2aa4745a5b27eb1be3cd156f9957b9cd23b1d398`，`LOCAL == REMOTE`。
- `cross-ops-repo`：此前已编辑 `hosts/cachyos-xt9060/jiozhaoyue.toml` 登记 `pixiv-ecosystem` 与两仓 `[[maintained_repos]]`（未提交，且该仓存在其他会话在途改动）。

## 7. 2026-12-31 14:22 上下文上限交接快照

### 7.1 三仓最新精确 SHA 与验证结果
- **`pixall-engine`**（`origin/main`）：`3e81fd2a77c3e77bc22fae7a42b095d1a9ae1e56`（`LOCAL == REMOTE`；`ruff format --check` 101 文件通过、`ruff check` 通过、`check_openapi_sync.py` 零漂移、`pytest` **119 passed, 2 skipped**；含 9×3×9 `domain_rules.py`、三档热度 `popularity.py`、统一任务账本 `ledger.py` + `fetcher.py` HTTP `Range`/`206`、外置设置 `settings_store.py`、`0003_v11_contracts` Alembic 迁移、Issue `#12` 自动合目录与原子 XMP 写回、口味包 JSON Schema 校验、`server/app.py` 新端点）。
- **`pixall-vision`**（`origin/main`）：`541dea94cc3188536f2809fe9ac6f52f76ec610a`（`LOCAL == REMOTE`；`ruff format --check` 16 文件通过、`ruff check` 通过、`pytest` **7 passed**；含 `domain_rules.py`、`schema.py` v1.1 扩展与 `exclude_none=True` 修复、`preference.py` 曝光负反馈权重、`server.py` `/api/v1/rules/evaluate`、`/api/v1/exposure/resolve`、`/api/v1/console-drivers`）。
- **`PiPixiv`**（`origin/master`）：基线 `6ba97ced9c71e8311b1bfa4d7693393b80ddd55b`（便携包 `PiPixiv-Portable-2.9.3.zip` 148,568,445 B 已验 `portable.marker` 与 `unzip -t`）；v1.1 契约改动已通过 `task-199` `./gradlew :common:data:jvmTest :common:datasource-remote:compileKotlinJvm :common:repository:jvmTest -PcomposePreview=true --no-daemon`（`BUILD SUCCESSFUL in 48s`，119 actionable tasks，81 executed），准备本轮提交推送。

### 7.2 已核清事实与未完成项
- **Issue `#2`**（`[Feature][P0]` 卡片右键/长按一键屏蔽画师与标签并双向同步引擎规则）：`EngineSettings.syncMuteRules` 开关已在 `EngineConnectionSection.kt:110` 与 `EngineSettingViewModel.kt` 落地，卡片菜单精确挂点位于 `common/ui/src/commonMain/kotlin/com/mrl/pixiv/common/compose/ui/illust/IllustItem.kt`，待接通菜单项与 `BlockingRepositoryV2` ↔ `EngineRepository.createRule`。
- **Issue `#12`**（`[Feature][P1]` 画师改名按 `creator_id` 自动合目录与 XMP 元数据写回）：引擎侧已在 `pixall-engine` `3e81fd2` 落地（`sidecar.py` + `worker.py` + `defaults.toml` `[library]`）。
- **CMP `wasmJs` 现状**：`build-logic/src/main/kotlin/pixiv.multiplatform.gradle.kts` 仅声明 `android`/`iosArm64`/`iosSimulatorArm64`/`jvm`，全仓零 `wasmJs` 目标；迁移须逐模块补 `wasmJs()` 并抽离 `mmkv-kotlin`、`OkHttp`/`Conscrypt`、`pipixiv-onnxruntime`、`nucleus-webview`。
- **`pixall-vision probe` 实测（Linux x86_64 / Python 3.12.16）**：`rocm_cli_present=true`、`vulkan_cli_present=true`、`onnxruntime_available=false`、`pillow_available=false`、`sqlite_vec_available=false`、`llama_cpp_present=false`，推荐 `MIGraphXExecutionProvider (rocm detected, install onnxruntime-rocm)`。
- **`.trellis/` 现状**：`pixall-engine=YES`、`PiPixiv=NO`、`pixall-vision=NO`。
- **环境/白名单缺口**：`cross-ops-repo` 路径未登记待另行提交 `hosts/cachyos-xt9060/jiozhaoyue.toml`；本机缺失 Android SDK；`pixall-engine` `psycopg`/`pymysql` 2 项测试跳过；真机 GPU/模型权重基准未跑。

### 7.3 下会话接手顺序
1. 推进 Issue `#2`：`BlockingRepositoryV2` 监听 `EngineSettings.syncMuteRules` 双向同步 `/api/v1/rules`，并在 `IllustItem.kt` 补充屏蔽画师/标签快捷入口（同步 13 语 + `check_localizations.py`）。
2. 在 `EngineSettingScreen` / `AiCuratedFeedScreen` 消费 v1.1 曝光策略、三档热度提示、任务账本热切与外部控制台驱动配置 UI（13 语 + 离线预览审核）。
3. 推进 CMP `wasmJs` 试点模块（`:common:data` / `:common:core` 先行）与 `.trellis/` 初始化。
4. 补跑真机 GPU / 模型权重基准（安装 `onnxruntime-rocm`/`pillow`/`sqlite-vec`）及 Android SDK/CI 出包验证。
