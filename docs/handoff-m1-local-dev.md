# PiPixiv × PixAll 本地快速开发与 M1 引擎驾驶舱交接文档

> 交接时间：2026-12-30
> 协作重点：**本地快速迭代与直接导出可用 `dist`（跳过等待远端 CI）**
> 规划真源：[docs/rfcs/product-roadmap.md](rfcs/product-roadmap.md)（`Status: Proposed`）
> 非业务台账：[docs/non-business-hardening.md](non-business-hardening.md)
> 历史分发快照：[docs/handoff-ci-distribution.md](handoff-ci-distribution.md)

---

## 1. 仓库与任务终态快照

- **本地 / 远端 `origin/master` 基线**：`55d99198`（同步一致）
- **活跃后台任务**：`0`（`pipixiv-m1-test-and-dist`、`pipixiv-watch-release` 均已按指令终止回收）
- **活跃子代理**：`0`
- **开放 PR**：`0`（PR `#11` `cross-spawn 7.0.6 -> 7.1.2` 已 Squash Merge，npm 漏洞归零）
- **开放 Dependabot 告警**：仅 `#44`（`engine/uv.lock` / `pillow 13.0.0` / `medium` / 无补丁版本；默认 Docker 镜像不含 `pillow`）
- **已导出本地产物**：
  - Python 引擎 wheel：`engine/dist/pixall-0.0.1-py3-none-any.whl`（99K，2026-12-30 06:23 构建）
  - 桌面端便携 `dist`：**尚未产出**（`:desktopApp:createDistributable` 在 `:common:ai:kspKotlinJvm` 阶段因交接指令主动中断，下一会话可直接执行）

---

## 2. 本会话已推送提交（`origin/master`）

| 提交 SHA | 说明 | 关键验证结果 |
|---|---|---|
| `c07ed0a1` | 加固 `kmp-fast-ci.yml` / `release.yml` / `develop.yml` / `engine-ci.yml` / `engine-release.yml` / `update-ios-source.yml` / `generate_altstore_source.py` / `test-linux-appimage.sh` | 4 条远端 CI 全 `success`（含 `Engine Release` 演练、`docker-smoke` 非 root `uid=10001`、OpenAPI 零漂移、未鉴权 `401` / Bearer `200`、缺失 `PIXALL_TOKEN_KEY` Fail-Closed、`--extra pg --extra mysql`） |
| `03b726ac` | `engine/` 39 个文件纯格式 `ruff format` 并启用 `ruff format --check` 门禁 | `ruff check` 与 `ruff format --check` 全通过 |
| `690028d1` | 新增 `.gitleaks.toml` + `gitleaks.yml`、`.github/actionlint.yaml` + `workflows-lint.yml`、`upstream-sync.yml`、`nightly.yml`（复用 `workflow_call`），补齐 `.gitattributes` 全局 LF / `.ps1,.bat,.cmd` CRLF 与 `web/next.config.ts` 安全响应头 | 本地 `gitleaks` 扫 1,914 提交零泄漏；`actionlint v1.7.12 -shellcheck=shellcheck` 零告警 |
| `dc5c9c5f` | Squash Merge PR `#11`（`cross-spawn 7.0.6 -> 7.1.2`） | `Upstream Sync`、`CodeQL`、`Nightly Smoke Checks` 全 `success` |
| `bc1296f8` | 隔离 `kmp-fast-ci` / `engine-ci` / `web-ci` 的 `concurrency.group`（加入 `${{ github.workflow }}`）并清理 `scripts/ecosystem_radar.py` 废弃 `agent-ready` 标签色值 | 6 条远端 CI 全 `success`（`Gitleaks`、`Workflows & Scripts Lint`、`Web CI`、`Engine CI`、`KMP Fast Checks`、`CodeQL`） |
| `55d99198` | 落盘 `docs/rfcs/product-roadmap.md`（手机看图轻打标 ↔ 电脑整理训练找图双端协同与 M0–M5）并更新 `docs/non-business-hardening.md` | SHA 同步一致 |

远端另行清理：已关闭过时 Issue `#13`（`v2.9.2` 评估），已移除 `#1-#5, #12` 废弃 `agent-ready` 标签。

**远端遗留说明**：此前 `workflow_dispatch` 触发的 `Production Builds` (`52624487213`, `edition=pure`, `prerelease=true`) 本地监视进程已取消；远端运行未主动 cancel，按用户后续需求可忽略或自行取消。

---

## 3. 工作区未提交改动（M1 引擎设置与驾驶舱，已通过全部单测与契约验证）

### 已修改文件（13 个）
- `common/data/src/commonMain/kotlin/com/mrl/pixiv/common/data/engine/EngineModels.kt`（修正 `jobType` 默认 `"discover"`、`mode` 默认 `"black"`，新增 `EngineJobPardonOut`、`EngineRulesReevaluateOut`）
- `common/data/src/commonTest/kotlin/com/mrl/pixiv/common/data/engine/EngineModelsTest.kt`（对齐 `source_type="specific_artist"`、`job_type="discover"`）
- `common/datasource-remote/src/commonMain/kotlin/com/mrl/pixiv/common/datasource/remote/EngineApi.kt`（新增 `pardonJob`、`reevaluateRules`）
- `common/repository/src/commonMain/kotlin/com/mrl/pixiv/common/repository/EngineRepository.kt`（对齐默认值，新增 `pardonJob`、`reevaluateRules`）
- `common/repository/src/commonMain/kotlin/com/mrl/pixiv/common/repository/di/RepositoryModule.kt`（注册 `@Single fun engineRepository(): EngineRepository`）
- `common/repository/src/commonTest/kotlin/com/mrl/pixiv/common/repository/EngineRepositoryTest.kt`（对齐 `"specific_artist"` / `"black"` 并覆盖 `pardonJob`、`reevaluateRules`）
- `common/core/src/commonMain/kotlin/com/mrl/pixiv/common/router/Navigation.kt`（新增 `Destination.EngineSetting`）
- `common/core/src/commonMain/kotlin/com/mrl/pixiv/common/router/NavigationManager.kt`（新增 `navigateToEngineSettingScreen()`）
- `common/core/src/commonMain/kotlin/com/mrl/pixiv/common/router/NavigationRecord.kt`（登记 `Destination.EngineSetting -> detailPaneSpec`）
- `common/core/src/jvmTest/kotlin/com/mrl/pixiv/common/router/NavigationSerializationTest.kt`（补登 `Destination.EngineSetting` 样本）
- `composeApp/src/commonMain/kotlin/com/mrl/pixiv/navigation/Navigation3MainGraph.kt`（挂载 `entry<Destination.EngineSetting> { EngineSettingScreen() }`）
- `feature/setting/src/commonMain/kotlin/com/mrl/pixiv/setting/SettingScreen.kt`（新增 `SettingPage.Engine`、`resolveSelectedSettingItem` 与 `app` 分组入口行）
- `feature/setting/src/jvmTest/kotlin/com/mrl/pixiv/setting/SettingAdaptiveLayoutTest.kt`（补登 `SettingPage.Engine` 映射断言）

### 新增文件（18 个）
- `feature/setting/src/commonMain/kotlin/com/mrl/pixiv/setting/engine/`：
  - `EngineSettingViewModel.kt`（`replay = 0` 无重放 `SharedFlow` 事件、精确对齐 `sources.py` 7 类 `source_type`）
  - `EngineSettingScreen.kt`（3 Tab：`连接与账号` / `抓取任务` / `过滤规则`，`SnackbarHost`）
  - `EngineConnectionSection.kt`（`SettingSwitchRow` 开关、外显地址/令牌编辑清空/恢复默认 `4001`、探测状态摘要、账号池列表与删除）
  - `EngineJobsSection.kt`（按 `sources.py` 建任务、任务列表与暂停/恢复/重试/特赦/取消）
  - `EngineRulesSection.kt`（黑/白名单、标签/画师/关键词、三级作用域增删与回溯重评）
- `lib_strings/src/commonMain/composeResources/values{,-zh-rTW,-en,-ja,-ko,-de,-fr,-es,-pt,-ru,-ar,-hi,-tr}/engine_cockpit.xml`（全部 13 语 × 72 键）

### 已实测通过项
- `python3 -B scripts/check_localizations.py`：13 Compose 语言、1,210 键；13 iOS 语言、3 键，全部通过
- `:common:data:jvmTest`、`:common:repository:jvmTest`、`:common:core:jvmTest`、`:feature:setting:jvmTest`（`-PcomposePreview=true`）：全部通过（其中 `core` + `setting` 耗时 `1m 18s` `BUILD SUCCESSFUL`）
- 真实 `pixall` FastAPI 应用 11 项请求载荷契约实测：`M1_ENGINE_E2E_CONTRACT_OK`（`401` 拦截、`status`、`accounts`、`jobs` 创建/列表/`pause`/`resume`/`retry`/`pardon`/`cancel`、`rules` 创建/列表/`reevaluate`/删除）
- `git diff --check`：干净
- `Modifier` 规范检查：全部显式 `modifier =` 且多链逐行缩进

---

## 4. 未完成项与本机环境限制

1. **桌面便携 `dist` 待完成导出**：因交接中断，`:desktopApp:createDistributable` 尚未产出可执行文件。
2. **M1 代码尚未提交推送**：等桌面 `dist` 导出实测启动通过后按中文 Conventional Commits 提交。
3. **本机 Android APK 出包前置缺失**：未检测到 Android SDK（`~/Android/Sdk`、`/opt/android-sdk`、`/usr/lib/android-sdk` 均无）及 `local.properties`；且 `app/build.gradle.kts:58-87` 的 `debug` 与 `release` 均绑定了 `pipixiv.jks` 与 `RELEASE_KEYSTORE_PASSWORD` / `RELEASE_KEYSTORE_ALIAS` / `RELEASE_KEY_PASSWORD`。
4. **M1 后续待写功能**（见 `docs/rfcs/product-roadmap.md`）：
   - `feature/picture/src/commonMain/kotlin/com/mrl/pixiv/picture/PictureScreen.kt`（行 853 / 980 附近）接入「推送至引擎下载」按钮（调 `engineRepository.createDownloadJob(sourceType = "manual_ids", ...)`）；
   - `EngineJobsSection` 接 `/api/v1/events` WebSocket 实时推流；
   - M2 收藏整理、手机轻打标与离线 `sync_outbox`；
   - M4 `engine/src/pixall/preference/inference/`（AMD MIGraphX / DirectML / Remote HTTP `worker-gpu`）。
5. **非阻断维护提示**：GitHub Actions 提示 `docker/build-push-action@v6`、`docker/setup-buildx-action@v3`、`astral-sh/setup-uv@v5` 仍面向 Node.js 20（当前强制运行于 Node.js 24 且全绿）。

---

## 5. 新会话接手直接执行命令（跳过等待远端 CI）

```sh
# 1. 直接导出本地可用桌面便携包（跳过 ProGuard 最快）
./gradlew :desktopApp:createDistributable --no-daemon
# 产物：desktopApp/build/compose/binaries/main/app/PiPixiv/bin/PiPixiv

# 2. 启动本机 Python 引擎（默认端口 4001）
cd engine && PIXALL_TOKEN_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')" \
  PIXALL_API_TOKEN="dev-token" uv run pixall serve

# 3. 联调通过后提交 M1 工作区改动（仅本地验证，无需苦等远端 CI）
# 若需正式 Linux AppImage / deb：
./gradlew :desktopApp:packageReleaseAppImage :desktopApp:packageReleaseDeb -Pdebug=false --no-daemon
```
