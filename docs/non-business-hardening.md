# PiPixiv × PixAll 非业务稳定性补全与验收台账

> **拆仓注记（2026-12-31）**：本台账记录的历史 `engine/` 目录及 `engine-ci.yml` / `engine-release.yml` 已迁出至独立仓 `jiozhaoyue/pixall-engine` 并从本仓移除；最新权威架构见 [docs/rfcs/architecture-and-learning-spec.md](rfcs/architecture-and-learning-spec.md)。

- **状态**：IN_PROGRESS
- **目标**：在推进业务功能开发之前，补全并验证所有非业务底座（CI/CD 流水线、发布可靠性、安全门禁、依赖与仓库治理、脚本健壮性、跨平台规范），确保全链路稳定可复现。
- **基线提交**：`4620b6eb` → 第一批加固 `c07ed0a1` → 第二批纯格式化与基础设施 `690028d1` → PR `#11` 合并 `dc5c9c5f`（`master`，与 `origin/master` 同步）

## 1. 远端快照与已核实事实

- `298d1ed6` 远端检查结果：
  - `Engine CI` (`52622213492`)：`success`
  - `KMP Fast Checks` (`52622213377`)：`success`
  - `CodeQL` (`52622212768`)：`success`
- `4620b6eb` 远端检查结果：
  - `CodeQL` (`52622606149`)：开局探测为 `in_progress`（待复核）
- 仓库 Secrets：`0` 个；仓库 Variables：`0` 个。
- 开放 Dependabot 告警：`#44`（`engine/uv.lock` / `pillow 13.0.0` / `medium` / 无补丁版本）。
- 开放 PR：`#11`（`dependabot/npm_and_yarn/web/cross-spawn-7.1.2`，`statusCheckRollup` 为空）。
- 开放 Issue：共 `9` 个，其中 `#13`（`v2.9.2` 评估）因已合流 `v2.9.3` 过时；`#1-#5, #12` 保留废弃 `agent-ready` 标签。

## 2. 已识别的非业务稳定性缺口

### A. 现有工作流漏洞与加固
1. **`kmp-fast-ci.yml`**：
   - `paths:` 缺失 `composeApp/**`、`iosExport/**`、`gradle/**`、`build.gradle.kts`、`gradle.properties`。
   - `Apache-2.0 / GPL-3.0` 静态隔离检查范围缺失 `iosExport/` 与 `iosApp/`。
   - 尚未纳入 `:build-logic:test`（须与 `-PcomposePreview=true` 的测试分开调用）。
2. **`release.yml`**：
   - `echo $ENCODED_STRING > keystore-b64.txt` 与 `echo $GOOGLE_SERVICE_JSON > app/google-services.json` 缺少双引号（多行 JSON 会受损）、缺少 `umask 077` 与 `always()` 清理明文密钥步骤。
   - 缺少推送标签（`vX.Y.Z` / `app-vX.Y.Z`）与 `gradle.properties` 中 `versionName` 的一致性校验。
   - `release` job 缺少 `needs.preflight.result == 'success'` 判定，缺少 `id-token: write` / `attestations: write` 与 `actions/attest-build-provenance` 产物溯源证明。
   - `copy_one` 中数组展开 `local matches=( $pattern )` 缺少安全路径处理。
3. **`develop.yml`**：
   - `android-foss` / `android-default` 同 `release.yml` 存在无引号密钥写入及缺 `umask 077` / 清理风险。
   - 末尾保留与 `release.yml` 重复的 `release` job（`if: startsWith(github.ref, 'refs/tags/v')`）。
4. **`engine-ci.yml`**：
   - 缺少 `ruff format --check` 检查。
   - `docker-smoke` 仅执行 `version`，缺少非 root UID、OpenAPI 输出校验与 `/api/v1/status` 鉴权/健康检查实测。
   - 缺少 `engine` 测试覆盖率输出与依赖审计检查（待确认 `pillow 13.0.0` 无补丁中危处理策略）。
5. **`engine-release.yml`**：
   - 缺少 `engine-vX.Y.Z` 标签与 `engine/pyproject.toml` 中 `version` 的一致性校验。
   - `release` job 正文尚未记录多架构 GHCR 镜像 digest 与 `SHA256SUMS.txt` 摘要信息。
6. **`update-ios-source.yml` / `scripts/generate_altstore_source.py` / `update-manga-manifest.yml`**：
   - 硬编码 `darriousliu/PiPixiv` 与 `pipixiv.com`，Fork 仓尚无法经仓库变量独立产出 `apps.json`。
7. **`renovate.json` / `.gitattributes` / 依赖更新配置**：
   - `renovate.json` 指向 `baseBranches: ["develop"]`（需核实远端分支与 Dependabot 现状）。
   - `.gitattributes` 仅约束 1 个夹具文件，缺少全局 LF 与 `.ps1` CRLF 规则评估。

### B. 待核查与待新增项（新增架构/脚本前须确认方案与落点）
- `gitleaks` 密钥泄漏扫描工作流
- Workflow 与脚本静态校验（`actionlint` / `shellcheck` / `test_ecosystem_radar.py`）
- `nightly.yml` 夜间跨端烟测工作流
- `upstream-sync.yml` 上游新版本检测与合流报告工作流
- `engine/` 中 `2 skipped` 测试原因、`ruff format` 与静态类型检查基线
- `web/` 安全响应头与商店合规静态支撑页现状
- `workflow_dispatch` 实测演练（`engine-release.yml` `push_image: false` 与 `release.yml` 无 Secrets 分支）

## 3. 执行进度

- [x] 全量读取 12 条 GitHub Actions 工作流、`docs/handoff-ci-distribution.md`、`docs/rfcs/ci-distribution-matrix.md`、`engine/pyproject.toml`、`engine/Dockerfile`、`scripts/generate_altstore_source.py`、`web/package.json`、`web/next.config.ts`
- [x] 复核 `298d1ed6` 三条远端 CI 全部 `success`
- [x] 定位 `engine/tests` 的 `2 skipped`：`tests/test_storage.py:33/35`（`psycopg` / `pymysql` 可选依赖未装）；`check_localizations.py` 全绿；`test_ecosystem_radar.py` 3/3 通过
- [x] 核实 `gitleaks dir` 5 处命中均为 Pixiv 公开 OAuth `client_secret` / `hash_secret` 常量（`Constants.kt`、`defaults.toml`），无私有凭据泄漏
- [x] 修复 `kmp-fast-ci.yml`（补全 `paths:`、`iosExport/`/`iosApp/` 隔离边界与独立 `:build-logic:test`）
- [x] 修复 `release.yml` 与 `develop.yml`（密钥安全写入+`umask 077`+`always()` 清理、版本校验、安全拷贝、`attest-build-provenance`、摘要正文、`python3`、移除 `develop.yml` 重复 `release` job）
- [x] 加固 `engine-ci.yml`（`pytest -rs`、`docker-smoke` 非 root UID / OpenAPI 零漂移 / `/api/v1/status` 401+200 鉴权烟测）与 `engine-release.yml`（标签与 `pyproject.toml` 版本一致性校验、镜像 digest 摘要）
- [x] 修复 `.github/scripts/test-linux-appimage.sh` 全部 `shellcheck` 警告与 `SC2018`/`SC2019`（本地 `shellcheck -S warning` 零告警）
- [x] 可配置化 `scripts/generate_altstore_source.py` 与 `update-ios-source.yml`（保持上游默认兼容，支持 Fork 独立开启）
- [x] 复核后台结果：Issue `#13` 已关闭，`#1-#5, #12` 已移除 `agent-ready`；`4620b6eb` `CodeQL` (`52622606149`) 已 `success`；`gitleaks git` 全历史扫描仅 6 处公开 Pixiv OAuth 常量命中，零真实私钥泄漏；`:build-logic:test` 本地通过
- [x] 本地实测验证：12 条工作流 YAML 解析通过；`pixall openapi` 与 `engine/openapi.json` 字节级一致；Docker `pixall:ci-smoke` 实测 `uid=10001`、OpenAPI 零漂移、未鉴权 `401` / Bearer `200`、缺失 `PIXALL_TOKEN_KEY` 时 Fail-Closed 拒启
- [x] 已在 `engine-ci.yml` / `engine-release.yml` 补齐 `--extra pg --extra mysql`（`uv.lock` 含纯 Python 驱动与预编译 `psycopg-binary`）并对齐 `update-ios-source.yml` 标签正则
- [x] 已提交并推送第一批加固 `c07ed0a1`（本地与远端 SHA 一致）；全部 4 条远端 CI 已 `success`：`Engine Release` (`52623774012`)、`KMP Fast Checks` (`52623733658`)、`Engine CI` (`52623733558`)、`CodeQL` (`52623730681`)
- [x] 已按用户确认落盘第二批全部 7 项非业务基础设施：`.gitleaks.toml` + `gitleaks.yml`、`workflows-lint.yml`、`upstream-sync.yml`、`nightly.yml`（复用 `workflow_call`）、`.gitattributes` 全局 LF 与 Windows 脚本 CRLF、`engine/` 纯格式 `ruff format`（39 文件）与 `ruff format --check` 门禁、`web/next.config.ts` 安全响应头
- [x] 本地 `.gitleaks.toml` 实测：1,914 个提交（46.41 MB）与工作区（15.38 MB）零泄漏通过；全部 16 条工作流 YAML 解析通过；`engine/` `ruff check` & `ruff format --check` 通过
- [x] 按 `actionlint v1.7.12` 实测补齐 `.github/actionlint.yaml`（登记 `xcode-27`）并修复 `ecosystem-radar.yml`、`engine-release.yml`、`release.yml` 全部 6 处 `shellcheck` 提示
- [x] `actionlint v1.7.12 -shellcheck=shellcheck` 复核通过（零报错零告警）
- [x] 已提交并推送第二批（`engine/` 纯格式化 + 门禁、以及新增工作流与安全配置）至 `690028d1`，SHA 校验一致
- [x] 已 Squash Merge PR `#11`（`cross-spawn 7.0.6 -> 7.1.2`）并删除远端分支，同步 `master` 至 `dc5c9c5f`
- [x] 已触发 `release.yml` 演练（`52624487213`，`edition=pure`, `prerelease=true`）以及 `upstream-sync.yml` / `nightly.yml` 演练
- [x] `Upstream Sync` (`52624520215`) 演练 `success`（8s）；`CodeQL` (`52624478009`) `success`；`Nightly Smoke Checks` (`52624526086`，含 `localizations` / `kmp-fast-ci` / `engine-ci` / `web-ci`) `success`；Alembic 迁移往返（`0001_initial_schema -> None -> 0001_initial_schema`）实测通过；`engine/docs/` 零旧端口/旧角色/旧基线漂移
- [x] 修复 `kmp-fast-ci.yml` / `engine-ci.yml` / `web-ci.yml` 的 `concurrency.group`（补入 `${{ github.workflow }}` 隔离 `workflow_call` 与 `push`）并移除 `scripts/ecosystem_radar.py` 残留废弃 `agent-ready` 标签色值（已推送 `bc1296f8`）
- [x] 按用户确认落盘后续产品与双端协同路线图：`docs/rfcs/product-roadmap.md`（`Status: Proposed`）
- [x] `bc1296f8` 全部 6 条远端 CI 已 `success`：`Gitleaks Secret Scan` (`52624696752`)、`Workflows & Scripts Lint` (`52624696753`)、`Web CI` (`52624696805`)、`Engine CI` (`52624696742`)、`KMP Fast Checks` (`52624696845`)、`CodeQL` (`52624695155`)
- [x] 记录非阻断提示：GitHub Actions 标注 `docker/build-push-action@v6`、`docker/setup-buildx-action@v3`、`astral-sh/setup-uv@v5` 仍面向 Node.js 20（当前强制运行于 Node.js 24 且全绿），待后续统一评估升级
- [ ] 待验收：`pipixiv-watch-release`（`Production Builds 52624487213` 四端演练）完成后标 `COMPLETED`

## 4. 阻塞与待决策项

- **非业务遗留（非阻断）**：Dependabot `#44`（`engine/uv.lock` / `pillow 13.0.0` / `medium` / 无补丁版本；默认 Docker 镜像不含 `pillow`）；Node.js 20 弃用提示涉及的 3 个 Action 后续择机升级。
- **业务与上架前置（见 `docs/rfcs/product-roadmap.md`）**：M1 启动引擎驾驶舱 UI；M4 启动前本机探针核验 AMD ROCm/MIGraphX 或 DirectML；M5 拍板 `store` 轨独立品牌名、`applicationId` / `bundleID` 与 npm `@<scope>`。
- **外部凭据**：仓库暂无签名 Secrets 与 `TELEGRAM_CHANNEL_ID`，签名产包与 Telegram 推送按需后续配置。
