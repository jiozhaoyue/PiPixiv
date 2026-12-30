# PiPixiv × PixAll CI 与分发交接快照（历史档案，分发口径已作废）

> **作废提示（2026-12-30）**：本文中的「六轨笛卡尔分发矩阵」「`store` 商业商店合规轨与分级硬锁」「`plus-embedded` 实验分支」口径已作废；当前项目前提为自由软件分发优先、主干零阉割、目标手机 Android 16 (API 36)+、取消笛卡尔矩阵。后续规划重新对齐后再出具新版 RFC。
> 生成时间：2026-12-30（交接快照）
> 历史规格：[docs/rfcs/ci-distribution-matrix.md](rfcs/ci-distribution-matrix.md)（`Status: Superseded`）
> 代码基线：`origin/master` = `298d1ed6aadc68f0514aafd8c2b50005d326ca0f`（提交本文档后以最新 `HEAD` 为准）

---

## 1. 仓库与远端实时快照

- **远端关系**：
  - `origin`：`https://github.com/jiozhaoyue/PiPixiv.git`（`master` 已推送且与本地一致）
  - `upstream`：`https://github.com/darriousliu/PiPixiv.git`（已合流至 `v2.9.3` / `47f8fb41`）
- **版本现状**：
  - KMP 应用：`gradle.properties` 中 `versionName=2.9.3`、`versionCode=20903`
  - Python 引擎：`engine/pyproject.toml` 中 `version = "0.0.1"`、`requires-python = ">=3.11"`
  - Web 官网：`web/package.json` 中 `next = "16.5.3"`、`private: true`
- **工作区与后台任务**：本交接前工作区干净，活跃子代理数 `0`，活跃后台任务数 `0`。
- **开放 PR（仅 1 个）**：
  - `#11` `build(deps-dev): bump cross-spawn from 7.0.6 to 7.1.2 in /web`（`dependabot/npm_and_yarn/web/cross-spawn-7.1.2`，创建于 `web-ci.yml` 新增之前故 `statusCheckRollup` 为空，`mergeable=UNKNOWN`）。
- **已清理关闭的 PR（6 个空壳占位 Draft PR）**：`#6`、`#7`、`#8`、`#9`、`#10`、`#16`（均仅含模板 `docs/features/issue-*-plan.md`），对应远端 `feat/issue-*` 分支已删除。
- **开放 Issues（9 个）**：
  - `#1` `[Feature][P0]` 桌面端多标签页浏览与快捷切页（保留旧标签 `agent-ready`）
  - `#2` `[Feature][P0]` 作品卡片右键/长按一键屏蔽画师与标签并双向同步引擎规则（保留旧标签 `agent-ready`）
  - `#3` `[Feature][P1]` 多维筛选面板（保留旧标签 `agent-ready`）
  - `#4` `[Feature][P1]` 以图反搜级联入口（SauceNAO / Ascii2D / IQDB）（保留旧标签 `agent-ready`）
  - `#5` `[Feature][P1]` 动图 Ugoira 精确帧延迟导出 GIF / WebP / MP4（保留旧标签 `agent-ready`）
  - `#12` `[Feature][P1]` 画师改名按 `creator_id` 自动合目录与 XMP 元数据写回（保留旧标签 `agent-ready`）
  - `#13` `[Radar]` 评估同步 `darriousliu/PiPixiv v2.9.2` 新特性（**已过时：本会话已合并 `v2.9.3`，新会话可直接关闭**）
  - `#14` `[Radar]` 评估同步 `Pixeval/Pixeval 5.1.1` 新特性
  - `#15` `[Radar]` 评估同步 `Notsfsssf/pixez-flutter 0.9.115` 新特性
- **开放 Dependabot 安全告警（由 47 条收敛至 1 条）**：
  - `#44`：`engine/uv.lock` / `pillow` `13.0.0` / `moderate` / `patched: none` / `ImageMath integer division and modulo can trigger a hardware exception`。注：默认 Docker 镜像未安装 `[preference]` extra，运行时镜像内不含 `pillow`。

---

## 2. 本会话已完成提交与实测证据

| 提交 SHA | 提交信息 | 核心改动与验收结果 |
|---|---|---|
| `0b85f253` | `chore(upstream): 合并上游 darriousliu/PiPixiv v2.9.3` | 零冲突合入 `47f8fb41`；完整保留 `DevicePreference`/`UserPreference`/`SettingRepository` 中的 `engineSettings`；`gradle.properties` 升至 `2.9.3 / 20903`、`web/` 升至 `next 16.5.3` |
| `01f7a3e2` | `fix(engine-bridge): 修复错误信息丢失并复用 HttpClient 连接池` | 修复 `EngineRepository.kt:165`（恢复 `"${it.code}: ${it.message}"`）、改为 `lazy` 复用单个 `HttpClient` 并新增 `close()`；修复 `EngineRepositoryTest.kt:85` 占位符并断言错误消息（XML 测试报告 3/3 通过）；同时包含 `git rm` 移除的空壳 `auto-feature-pr.yml` / `auto_feature_pr_agent.py` / `test_auto_feature_pr_agent.py` |
| `e40a860a` | `docs(rfc): 定稿多维笛卡尔分发矩阵与 CI 架构规范` | 写入 `docs/rfcs/ci-distribution-matrix.md`（`Status: Accepted`）；修复 `AGENTS.md` 中失效的 `web/AGENTS.md` 引用指向 `web/README.md` |
| `d22df626` | `ci: 移除空壳占位 PR 流水线，补齐 web CI 与许可隔离门禁并修复发布/通知工作流` | 新增 `web-ci.yml`；`kmp-fast-ci.yml` 新增 `Apache-2.0` ↔ `engine/` 静态隔离门禁并扩至全量 `:common:data:jvmTest :common:repository:jvmTest`；`release.yml` 修复缺密钥死锁、生成 `SHA256SUMS.txt`、支持 `app-v*`/`v*` 与 `edition`（`pure`/`store`/`plus`）；`telegram-release.yml` 新增仓库与 `vars.TELEGRAM_CHANNEL_ID` 门控；`ecosystem-radar` 降噪并扩充 4 个关注仓（17 个总计），移除自动打 `agent-ready` 标签 |
| `de6c6974` | `fix(engine): 升级 Python 基线至 >=3.11 并重锁官方 PyPI uv.lock 消除 Pillow 12.3.0 安全告警` | 移除 `tomli` Python 3.10 分支；`ruff` 修复 `py311` 提示（19 处）；隔离本机配置重锁纯净官方 PyPI `uv.lock`（`pillow` 单一 `13.0.0`、`tsinghua` 计数 0）；`engine-ci.yml` 矩阵更新为 `["3.11", "3.13"]`；本地 `pytest` 114 passed / 2 skipped、`uv build --wheel` 通过；`5 critical + 24 high` Dependabot 告警清零 |
| `750fa290` | `fix(engine-bridge): 将 EngineSettings 默认端口对齐至引擎真源 4001` | 对齐 `EngineSettings.DEFAULT_BASE_URL` 与 `engine/src/pixall/config/defaults.toml` 的 `4001`；`:common:data:jvmTest -PcomposePreview=true` 通过 |
| `298d1ed6` | `feat(engine,ci): 统一 sentry 命名为 monitor，补齐多架构 Dockerfile、发布工作流与 OpenAPI 漂移门禁` | 替换 `engine/` 全部 18 处历史 `sentry` 为 `monitor`（零残留）；新增 `engine/scripts/check_openapi_sync.py` 与 `engine-ci.yml` OpenAPI/Docker 烟测；新增 `engine/Dockerfile`（`python:3.13-slim` + `uv:0.14.0` `--no-editable`，本机实测 `314MB`、`pixall version` 与 `pixall openapi` 正常）、`engine/.dockerignore`、`.github/workflows/engine-release.yml`（`engine-v*` 触发 GHCR `amd64/arm64` + wheel/sdist + `SHA256SUMS.txt` + Provenance） |

### 远端 CI 实测结果表

| 提交 | 工作流 | 运行 ID | 状态 | 说明 |
|---|---|---|---|---|
| `d22df626` | `Localization Checks` | [52621321297](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621321297) | `success` | 13 语言校验通过 |
| `d22df626` | `Web CI` | [52621321313](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621321313) | `success` | `npm ci && lint && typecheck && build` 首跑通过 |
| `d22df626` | `KMP Fast Checks` | [52621321548](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621321548) | `success` | 含隔离门禁与全量 `data`/`repository` 单测 |
| `d22df626` | `Dependabot Updates` | [52621378035](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621378035) | `failure` | 历史提交仍含 `Pillow 12.3.0`，已在 `de6c6974` 根治 |
| `de6c6974` | `Dependency Graph` | [52621659779](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621659779) | `success` | 依赖图已刷新，告警从 47 降至 1 |
| `de6c6974` | `Engine CI` | [52621644097](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621644097) | `success` | 2 OS × Python 3.11/3.13 全通过 |
| `de6c6974` | `CodeQL` | [52621643536](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52621643536) | `success` | 静态安全扫描通过 |
| `298d1ed6` | `Engine CI` | [52622213492](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52622213492) | `success` | 含 OpenAPI 漂移门禁与 Docker `amd64` 烟测 |
| `298d1ed6` | `KMP Fast Checks` | [52622213377](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52622213377) | **`in_progress`（待复核）** | 新会话开局必查 |
| `298d1ed6` | `CodeQL` | [52622212768](https://github.com/jiozhaoyue/PiPixiv/actions/runs/52622212768) | **`in_progress`（待复核）** | 新会话开局必查 |

---

## 3. 已拍板核心架构决策摘要（详情见 RFC）

1. **六大产品轨（删除撞名 `sentry` 独立轨，巡检并入 `engine` 的 `monitor` 子命令）**：
   - `pure`（`com.mrl.pixiv`，`Apache-2.0`，对齐上游，走 GitHub / Obtainium / SideStore `apps.json`）
   - `store`（Google Play / App Store 正式合规上架轨，`Apache-2.0`，独立品牌名/包名 + 分级硬锁 + 隐私政策页 + `AAB` 16 KB 页校验 + 正式签名 `IPA`）
   - `plus`（`com.mrl.pixiv.plus`，`Apache-2.0` 壳 + HTTP 接引擎驾驶舱，同机并存）
   - `plus-embedded`（Android 独立实验分支验证 `Chaquopy 17+ / Python 3.13+`，`com.mrl.pixiv.embedded`，实验合包整体标 `GPL-3.0-or-later`）
   - `engine`（单一包/镜像：`serve` / `cli` / `monitor`，`GPL-3.0-or-later`）
   - `worker-gpu`（独立可选推理镜像/插件：`migraphx` / `directml` / `cpu`）
2. **仓库与许可隔离**：单仓整并 + 严格 HTTP/进程隔离 + CI 静态门禁（已落地）。
3. **打包基座**：复用仓内已有 `nucleus = 3.0.10`（覆盖 Win/Mac/Linux 多种格式与自动更新 API；`Velopack` 对 JVM 仍是 `"Planned"`）。
4. **首期矩阵（Tier 0）**：Android `arm64-v8a` APK + `store` `AAB`、iOS IPA、Win `x64` MSI、Mac `arm64` DMG、Linux `x64` AppImage & deb、GHCR `amd64/arm64` Docker + `wheel`/`sdist` + `SHA256SUMS.txt` + Artifact Attestations。
5. **npm 定位**：`web/` 永久 `private: true`；按 `sdk-vX.Y.Z` 独立从 `engine/openapi.json` 自动生成并发布 `@<scope>/pixall-client`（阶段 2 追加 `@<scope>/pixall-mcp` 与 `npx` 薄启动器），全走 **GitHub Actions OIDC Trusted Publishing + `--provenance`**。
6. **版本与节奏**：多命名空间解耦（`app-vX.Y.Z-pN`、`engine-vX.Y.Z`、`sdk-vX.Y.Z`、`inference-vX.Y.Z`、`embedded-vX.Y.Z`），每周 1 次 `prerelease`，上游新版后 48h 内合流 PR。

---

## 4. 全部未完成事项清单（按优先级）

### P0：新会话开局必核与待收口

1. **复核 `298d1ed6` 剩余 2 条运行中 CI**
   - 对象：`KMP Fast Checks #52622213377`、`CodeQL #52622212768`（以及本交接提交若触发的检查）。
   - 命令：`gh run list -R jiozhaoyue/PiPixiv --limit 8 --json databaseId,workflowName,headSha,status,conclusion,url`。
   - 验收：全部 `success`，失败项立即拉日志修复。
2. **清理过时 Issue `#13` 与评估 PR `#11`**
   - `#13` 针对 `darriousliu/PiPixiv v2.9.2`，本仓已合流 `v2.9.3`，可直接带说明关闭。
   - PR `#11`（`cross-spawn 7.0.6 -> 7.1.2`）：先 rebase/reopen 触发新建的 `web-ci.yml`，绿灯后合并或关闭（同步核对 `web/package-lock.json` 与 `v2.9.3` 升级冲突）。
   - 可顺手移除已打开 Feature Issue `#1-#5, #12` 上遗留的 `agent-ready` 标签（空壳 bot 已移除）。
3. **验证一次 `engine-release.yml` 与 `release.yml` 的 `workflow_dispatch` 演练**
   - 目标：实测 `.github/workflows/engine-release.yml`（`push_image: false`）与 `.github/workflows/release.yml`（无签名 Secrets 分支）的真实可执行性，确保首个 `engine-v0.1.0-alpha.1` / `app-v2.9.3-p1-rc.1` 标签发布顺畅。

### P1：阶段 1 剩余核心工程项

4. **拍板 `store` 轨独立品牌名、`applicationId` / `bundleID` 与 npm `@<scope>`**
   - **阻塞点**：上架 Google Play / App Store 必需独立品牌名、独立包名与图标（避开上游 `com.mrl.pixiv` 与 Pixiv 商标冲突风险）；npm SDK 发布前需确认 scope 名称与包名。
   - **执行前置**：须先通过提问工具让用户拍板精确名称后再写 Gradle / Xcode / npm 配置。
5. **Gradle / KMP 落地 `edition`（`pure` / `store` / `plus`）与 `-PenableEngineBridge` 开关**
   - 涉及：`app/build.gradle.kts`、`desktopApp/build.gradle.kts`、`iosApp/Configuration/Config.xcconfig`、`build-logic/`、`gradle.properties`。
   - 验收：`pure`（`com.mrl.pixiv`）不含引擎 UI 与额外权限；`plus`（`com.mrl.pixiv.plus`）启用引擎桥接；`store` 使用独立包名/图标、内容分级硬锁并支持产出签名 `AAB` + `readelf -l` 16 KB ELF 页对齐校验门禁。
   - 同步修正 `release.yml`，把 `edition` 参数真实透传到 Gradle 与各平台任务并生成对应文件名。
6. **客户端真实接通 `engine/` 驾驶舱 UI（解决 `EngineRepository` 当前零 UI 调用）**
   - 涉及：`feature/setting/`（引擎地址/Bearer Token/启用开关/联通性探测，默认端口 `4001`）、`feature/picture/` / `feature/artwork/`（一键推送作品或画师至引擎下载队列）、规则屏蔽双向同步（对接 `/api/v1/rules`）、`lib_strings/`（**必须同步补齐全部 13 种语言并通过 `python3 scripts/check_localizations.py`**）。
   - 注意：`AGENTS.md` 规定一次性提示走无重放 `SharedFlow(replay = 0)`、UI 改动须遵循 `docs/ui-review-workflow.md` 离线截图审核。
7. **`engine/` 实际实现与清理债项**
   - 实现 `pixall monitor` 子命令（当前仅为文档/配置角色，CLI 尚未落地）。
   - 清理 `engine/research/` 或历史文档中若有新增的无效占位，按需推进 Issue `#12`（画师改名合目录与 XMP 写回）、`#5`（Ugoira 精确转码）、`#4`（以图反搜 `PicImageSearch`）。
   - 补齐 `engine-ci.yml` 的 `ruff format --check`、`mypy`/`pyright`、PostgreSQL/MySQL service container 集成测试与覆盖率门槛（按 RFC 分步推进）。
   - 确认 `engine/tests` 中 `2 skipped` 用例原因，在 CI 可运行条件满足后打开。

### P2：阶段 2 分发、商店合规与 npm 生态

8. **`web/` 补齐 `store` 轨必需页面**
   - 在 `web/`（Next.js 16，维持 `private: true`）新增隐私政策、数据安全披露、账号/本地数据清除说明与技术支持页（支持多语言），用于 Google Play / App Store 审核必填 URL。
9. **`store` 轨签名与商店自动提审流水线**
   - 配置 GitHub Secrets（Play Service Account、Upload Keystore、App Store Connect API Key、Match/签名证书）；接入 `AAB` 上传与 TestFlight/ASC 上传（复用 `fastlane/`）。
10. **iOS 侧载源 Fork 独立化与 `apps-plus.json`**
    - 目前 `.github/workflows/update-ios-source.yml` 与 `update-manga-manifest.yml` 仍硬编码 `github.repository == 'darriousliu/PiPixiv'`；在 Fork 仓发 `app-v*` 正式版前，需改为基于仓库变量切换目标源（产出独立 `apps.json` 与 `apps-plus.json`），严禁冒用上游源路径。
11. **npm SDK 自动化发布（`sdk-vX.Y.Z`）**
    - 新建独立包目录（如 `packages/pixall-client`），使用 `openapi-typescript` / `@hey-api/openapi-ts` 从 `engine/openapi.json` 生成强类型 TS SDK；增加 CI 漂移检查与 `package-smoke`；配置 npm **OIDC Trusted Publishing + `--provenance`**（零长驻 `NPM_TOKEN`）。
    - 后续按需追加 `@<scope>/pixall-mcp` 与 `npx` 薄启动器。
12. **二期桌面扩充矩阵与包管理器自动 PR**
    - 复用 `Nucleus 3.0.10` 按需开启 `NSIS`/`MSIX`/便携 `zip`/`rpm`/`Flatpak`/`Snap` 与 `pkg.tar.zst`、Win/Mac/Linux 双架构、桌面 `sidecar` 单文件可执行（Nuitka/PyInstaller）；
    - 自动提 PR 至 `WinGet`、自建 `Scoop` bucket、自建 `Homebrew` tap、`AUR`（`-bin`）。
13. **L1 / L3 自动化补完**
    - 新增 `gitleaks` 密钥泄漏扫描、`nightly.yml`（含容器多架构与桌面烟测）、`upstream-sync.yml`（监控 `upstream/master` 新 tag 自动开**单个**合流 Draft PR，48h 内合流）。
14. **可选 `worker-gpu` 与 `[preference]` 插件矩阵**
    - 独立 `inference-wheels.yml` 与 `inference-vX.Y.Z` 标签：Linux AMD `migraphx`、Windows `directml`、轻量 `cpu`；重型运行时严禁进主 App 安装包。

### 实验轨道（独立分支隔离）

15. **`plus-embedded`（Android 内嵌引擎实验）**
    - 在独立分支与独立工作流验证 `Chaquopy 17+ / Python 3.13+`；
    - 核实 `cryptography` 等原生 wheel 的 16 KB ELF 页对齐（`readelf -l`）、APK 压缩体积上限（Play 上限 200 MB）与 WorkManager/前台服务后台保活；
    - 实验产物独立包名 `com.mrl.pixiv.embedded`、明确标示 `GPL-3.0-or-later`、仅落 Pre-release（`embedded-vX.Y.Z-exp.N`）。

---

## 5. 上游生态一手对标速查（2026-12 实测）

- **客户端**：`darriousliu/PiPixiv`（377★，Apache-2.0，7 工作流，F-Droid `AllowedAPKSigningKeys` + SideStore `apps.json` + 卫星仓拆分）；`Pixeval/Pixeval`（3,220★，GPL-3.0，Velopack 36 资产，自动 `generate-notes`）；`Notsfsssf/pixez-flutter`（13,883★，GPL-3.0，3 工作流极简）；`txperl/PixivBiu`（1,531★，MIT，24 资产，`checksums.txt + minisig + latest*.yml` + Docker）；`magic-cucumber/Pixiv-MultiPlatform`（210★，GPL-3.0，`spotlessCheck` + `AboutLibraries`）；`asadahimeka/pixiv-viewer(-app)`（1,007+718★，AGPL-3.0，核心/壳拆仓）。
- **引擎 / 工具**：`mikf/gallery-dl`（主力迁 Codeberg，GitHub 4 工作流）；`Nandaka/PixivUtil2`（2,710★，BSD-2）；`xuejianxianzun/PixivBatchDownloader`（5,945★，GPL-3.0，浏览器扩展 `.crx`/`.zip`）；`y-young/nazurin`（331★，MIT）；`kitUIN/PicImageSearch`（749★，MIT）；`eggplants/get-pixivpy-token`（204★，MIT）。
- **npm 生态**：活跃包为 `redtidev1918/PixivFlow`（`pixivflow@3.10.2`，13 工作流工程化标杆）、`book000/pixivts`（`@book000/pixivts@0.64.0`，TS SDK + release-pr）、`redtidev1918/pixiv-token-getter@3.0.0`；`@pixiv/*` 为官方 3D VRM 套件。

---

## 6. 本会话踩坑沉淀与操作红线

1. **重锁 `engine/uv.lock` 必须隔离本机配置**：本机全局 `uv` 配置含清华源，直接 `uv lock` 会写入 1,160 处 `tsinghua` URL 影响海外 Runner；须使用：
   ```sh
   cd engine && env -u UV_INDEX_URL -u UV_DEFAULT_INDEX UV_CONFIG_FILE=/dev/null uv lock --default-index https://pypi.org/simple
   ```
2. **Docker 多阶段构建必须加 `--no-editable`**：`uv sync` 默认 editable 安装会指向 builder 源码目录，runtime 仅拷贝 `.venv` 会报 `ModuleNotFoundError: No module named 'pixall'`。
3. **默认端口唯一真源是 `4001`**（`engine/src/pixall/config/defaults.toml:107` 与 `EngineSettings.kt:29` 已对齐）；`role=server` 时 `create_app` 强校验 `PIXALL_API_TOKEN`，`HEALTHCHECK` 已带可选 Bearer 头。
4. **F-Droid `com.mrl.pixiv` 已绑定上游签名钥**：本仓 `release.yml` 保留上游 `sed -i '/firebase/d'` 对齐行为，`store` / `plus` / `plus-embedded` 须使用独立 `applicationId`。
5. **商店审核条款检索提示**：本机门禁会拦截含敏感分级词的直抓检索，后续核实 Google Play / App Store 条款时使用合规官方文档检索词或人工查阅。
6. **命令托管与分页器**：本机环境要求命令经 `systemd-run --user --pipe --wait` 托管；执行 `git` 须带 `GIT_PAGER=cat` 与 `--no-pager` 防止分页器挂起；访问仓库外脚本（如 `~/.local/bin/check-ci-green`）受白名单限制，统一使用 `gh run list` 查远端 CI。
7. **规则与文案底线**：改动 `common/` / `feature/` 时先核对 `AGENTS.md` 与 `docs/engineering-guardrails.md`；全部中文输出、文档与提交信息遵循正向直写；涉及 UI 改动与 13 语言资源须跑 `python3 scripts/check_localizations.py`。

---

## 7. 新会话接手第一条可执行动作

1. 先运行 `gh run list -R jiozhaoyue/PiPixiv --limit 8` 复核 `298d1ed6`（及本交接提交）的 `KMP Fast Checks #52622213377` 与 `CodeQL #52622212768` 是否全绿。
2. 关闭已过时的 `#13`，核对并处理 PR `#11`。
3. 向用户确认 **`store` 轨独立品牌名、`applicationId` / `bundleID` 与 npm `@<scope>`**，随后立即启动第 5、6 项（Gradle `edition` 开关 + `feature/setting` 引擎驾驶舱 UI + 13 语言同步）。
