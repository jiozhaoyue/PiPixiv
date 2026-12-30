# PiPixiv × PixAll 多维笛卡尔分发矩阵与 CI 架构规范（已作废）

- **Status**: Superseded（2026-12-30 作废：取消六轨笛卡尔矩阵、`store` 商业商店合规硬锁与 `plus-embedded` 实验膨化；项目主路线切换为自由软件分发优先、主干零阉割、目标手机 Android 16 (API 36)+、便携包随文件夹走）
- **Date**: 2026-12-30
- **Scope**: 根目录 KMP 应用（`Apache-2.0`）、`engine/` 无头 Python 引擎（`GPL-3.0-or-later`）、`web/` 官网与隐私政策/动态软件源（`private: true`）、`npm` 自动生成 SDK 与可选薄桥接包。

## 1. 已拍板总原则

1. **单仓整并 + 严格进程/许可隔离**：根仓保持 `Apache-2.0`，`engine/` 保持 `GPL-3.0-or-later`；主 App 壳与引擎之间仅通过 HTTP/OpenAPI 与独立进程通信，CI 静态门禁阻断 KMP/Gradle 直接引用 `engine/` 源码或产物。
2. **命名去歧义**：崩溃上报 SDK（Firebase / Sentry）仅属于「遥测维度（`default` vs `foss`）」；原 `engine/` 文档中生造的 `sentry` 角色全面废除并统一收归 `engine` 单一包/容器内的 `monitor` 子命令（账号存活巡检与关注变更告警）。
3. **商店合规正式立项**：`Google Play` 与 `Apple App Store` 正式纳入主目标，通过独立 `store` 轨道与独立包名/品牌隔离，复用同一套 KMP 共享代码。
4. **复用现有基座零造轮子**：桌面端打包与自动更新直接复用仓内已引入的 `nucleus = 3.0.10`（不引入缺少原生 JVM SDK 的 `Velopack`）。
5. **移动端与桌面端耦合分层**：`remote` 全端通用 + 桌面 `sidecar` 按需扩展包 + Android 独立实验分支验证 `Chaquopy 17+ / Python 3.13+` 内嵌方案。

## 2. 十维笛卡尔矩阵与六大产品轨

### 2.1 六大产品能力轨

| 轨道 | 定位与职责边界 | 包名 / 标识 | 许可证 | 分发载体 |
|---|---|---|---|---|
| **`pure`** | 纯浏览客户端：看图、小说阅读/AI 翻译、ECH、多账号手动切换、单机基础下载；零爬虫/引擎 UI | `com.mrl.pixiv`（对齐上游） | `Apache-2.0` | GitHub Release / Obtainium / SideStore `apps.json`（注：F-Droid 官方 `com.mrl.pixiv` 仅跟随上游签名钥） |
| **`store`** | 正式商店合规轨：独立品牌名与图标、内容分级硬锁、隐私政策页与数据安全披露 | 独立 `applicationId` / `bundleID`（待品牌命名确认） | `Apache-2.0` | Google Play（`AAB` + 16 KB 页校验）/ App Store & TestFlight（正式签名 `IPA`） |
| **`plus`** | 增强客户端：开启 `-PenableEngineBridge=true`，接入引擎驾驶舱、一键入队、规则双向同步、委托转码 | `com.mrl.pixiv.plus`（与 `pure`/`store` 同机并存） | `Apache-2.0`（壳） | GitHub Release / Obtainium / `apps-plus.json` |
| **`plus-embedded`** | Android 独立实验轨：在独立实验分支验证 `Chaquopy 17+ / Python 3.13+` 内嵌引擎 | `com.mrl.pixiv.embedded` | `GPL-3.0-or-later`（合包产物整体标记） | 独立实验工作流 & Pre-release，严守体积预算与 16 KB ELF 页对齐 |
| **`engine`** | 单一无头 Python 核心引擎：统一承载 `serve`、`cli`、`monitor` 子命令（彻底移除旧 `sentry` 独立轨） | `pixall` / `ghcr.io/<owner>/pixall` | `GPL-3.0-or-later` | GHCR 多架构 Docker（`linux/amd64` + `linux/arm64`）、PyPI `wheel`/`sdist`、二期桌面 `sidecar` 单文件 |
| **`worker-gpu`** | 独立可选推理插件/镜像（`[preference]`）：`migraphx` / `directml` / `cpu` | `ghcr.io/<owner>/pixall-gpu` | `GPL-3.0-or-later` | 独立按需工作流与标签，与主 App 体积彻底解耦 |

### 2.2 完整正交维度

| 维度 | 合法取值 | 说明 |
|---|---|---|
| `edition` | `pure` / `store` / `plus` / `plus-embedded` / `engine` / `worker-gpu` | 上表六轨 |
| `telemetry` | `foss` / `default` | `foss` 经 `-PapplyFirebasePlugins=false` 与 `verifyFossDependencies` 硬拦 Firebase/Sentry/GMS |
| `engine_mode` | `none` / `remote` / `sidecar` / `embedded` | `plus` 默认 `remote`，桌面二期加 `sidecar`，`embedded` 仅限 Android 独立实验分支 |
| `inference` | `none` / `cpu` / `migraphx` / `directml` / `remote-gpu` | 独立扩展按需加载 |
| `os` | `android` / `ios` / `windows` / `macos` / `linux` / `docker` / `web` | `web/` 为部署站点，永久 `private: true` |
| `arch` | Android：`arm64-v8a`（二期扩 `armeabi-v7a`/`x86_64`/`universal`）；桌面：`x64`/`arm64`；Docker：`amd64`/`arm64` | 控制单版产物数量 |
| `format` | `apk` / `aab` / `ipa` / `msi` / `nsis` / `msix` / `zip` / `dmg` / `pkg` / `appimage` / `deb` / `rpm` / `pkg.tar.zst` / `flatpak` / `snap` / `wheel` / `sdist` / `oci` / `bin` / `npm` | 桌面打包复用 `Nucleus 3.0.10` |
| `signing` | `signed` / `adhoc` / `unsigned` / `attested` | 缺密钥时显式跳过对应变体或产未签名包并在正文标注；全产物附 `SHA256SUMS.txt` 与 Artifact Attestations |
| `channel` | `dev` / `nightly` / `rc` / `stable` / `experimental` | `experimental` 专供 `plus-embedded` |

## 3. 版本命名空间与迭代节奏

| 命名空间 | 标签格式 | 说明 |
|---|---|---|
| **App 主线（`pure` / `store` / `plus`）** | `app-vX.Y.Z-pN`（兼容 `vX.Y.Z`） | 跟随上游 `darriousliu/PiPixiv` `X.Y.Z`，`pN` 为本仓增强修订号 |
| **Python 引擎** | `engine-vX.Y.Z` | 独立 SemVer（当前 `0.0.1` 起步） |
| **npm SDK / 桥接包** | `sdk-vX.Y.Z` | 从 `engine/openapi.json` 自动生成 |
| **推理插件** | `inference-vX.Y.Z` | 按需独立发版 |
| **Android 内嵌实验** | `embedded-vX.Y.Z-exp.N` | 仅落 Pre-release，与主线彻底隔离 |

- **发布节奏**：每周固定 1 次 `prerelease`；每次 `upstream`（`darriousliu/PiPixiv`）发布新稳定版后 **48 小时内**合流同步 PR。

## 4. 分期矩阵与分发渠道

### 首期（Tier 0：当前阶段 0～1 必出）

- **App 核心构建**：Android `arm64-v8a` APK + `store` `AAB`（含 `readelf -l` 16 KB ELF 页对齐校验）、iOS（`unsigned`/`adhoc` IPA + `store` 签名路径占位）、Windows `x64` MSI、macOS `arm64` DMG、Linux `x64` AppImage & deb。
- **Engine 核心构建**：GHCR 多架构 Docker 镜像（`linux/amd64` + `linux/arm64`，单镜像覆盖 `serve`/`cli`/`monitor`）+ `wheel` / `sdist`。
- **供应链元信息**：`SHA256SUMS.txt`、GitHub Artifact Attestations、中英双语 Release Notes。
- **首期渠道**：GitHub Release、Obtainium、SideStore/AltStore/Feather `apps.json`、GHCR；同时启动 `store` 轨提审准备（独立品牌/包名、`web/` 隐私政策与数据安全披露页、分级内容硬锁）。

### 二期（Tier 1：主线闭环验收后开启）

- **增强与扩充格式**：启用 `plus` 独立安装包（`com.mrl.pixiv.plus`）+ `apps-plus.json`；扩展 `Nucleus 3.0.10` 输出 `NSIS`/`MSIX`/便携 `zip`/`rpm`/`Flatpak`/`Snap` 与 `pkg.tar.zst`；补齐 Windows/Linux/macOS 双架构与桌面 `sidecar` 单文件可执行。
- **包管理器自动化 PR**：WinGet、自建 Scoop bucket、自建 Homebrew tap、AUR（`-bin`）；持续完善 Flathub 与官方软件源。
- **Android 内嵌实验**：在独立分支与独立实验 workflow 验证 `Chaquopy 17+ / Python 3.13+`（检查 `cryptography` 等 wheel 16 KB 页对齐、APK 体积上限与后台保活边界）。

## 5. npm 分发与自动化发布规范

- **`web/`**（Next.js 16 官网 + 动态 `apps.json` + `store` 轨必需的隐私政策/数据安全/支持页）：永久保持 `private: true`，零发布 npm。
- **零重复 npm 产物（全部以 `engine/openapi.json` 为单一真源）**：
  1. **`@<scope>/pixall-client`（首期独立 `sdk-vX.Y.Z` 发布）**：使用 `openapi-typescript` / `@hey-api/openapi-ts` 自动生成强类型 TS SDK，CI 校验零漂移。
  2. **`@<scope>/pixall-mcp`（阶段 2 追加）**：薄 MCP 桥接包，调用 `pixall serve` `/api/v1/*`。
  3. **`npx` 薄启动器（阶段 2 追加）**：仅检测并拉起 `uvx pixall` 或预编译二进制，避免把 Python 运行时打进 npm tarball。
- **安全发版链路**（对标 `redtidev1918/PixivFlow` 与 `book000/pixivts`）：**GitHub Actions OIDC Trusted Publishing + `--provenance`**（免长驻 `NPM_TOKEN` 明文秘钥）+ `package-smoke` 安装冒烟测试 + `version-sync-check`。

## 6. 分层 CI 体系与硬门禁

| 层级 | 工作流 | 职责 |
|---|---|---|
| **L0 快检** | `kmp-fast-ci.yml`、`engine-ci.yml`、`web-ci.yml`、`localizations.yml`、`fastlane.yml` | 13 语言校验、Fastlane、`web` lint/typecheck/build、`engine` ruff/docs-i18n/pytest/wheel、KMP 单测 + **`Apache-2.0` ↔ `engine/` 静态隔离门禁** |
| **L1 安全与定时** | `CodeQL`、Dependabot/Renovate、后续 `gitleaks` 与 `nightly` | 依赖漏洞、密钥防泄漏、夜间跨端烟测与 Docker 构建 |
| **L2 发布矩阵** | `release.yml`（及后续 `engine-release.yml`、`sdk-release.yml`、`embedded-exp.yml`、`inference-wheels.yml`） | 按标签命名空间独立触发；缺失签名密钥时跳过对应签名变体，其余产物正常汇总生成 `SHA256SUMS.txt` |
| **L3 生态与同步** | `ecosystem-radar.yml`（已降噪扩容）、后续 `upstream-sync.yml` | 周报追踪头部上游与活跃 npm 包；禁用空壳占位自动 Draft PR；上游发新稳定版后 48h 内合流 |

## 7. 阶段落地进度与后续待办

1. **已完成（阶段 0 + 阶段 1 前半）**：同步上游 `v2.9.3`；修复 `EngineRepository` 错误丢失、连接复用与默认端口 `4001` 对齐；移除空壳 `auto-feature-pr` 并清理 6 个占位 Draft PR；补齐 `web-ci.yml`、`Apache-2.0` ↔ `engine/` 静态隔离门禁、`release.yml` 防缺私钥死锁、`telegram-release.yml` 仓库门控；升级 `engine/` Python 基线至 `>=3.11` 并重锁官方 PyPI `uv.lock`（清零 5 critical / 24 high Dependabot 告警）；将 `engine/` 历史 `sentry` 命名全部统一为 `monitor`；新增 `engine/Dockerfile`（amd64/arm64 多架构）、`.github/workflows/engine-release.yml` 与 `engine/scripts/check_openapi_sync.py` 漂移门禁。
2. **阶段 1 剩余待办**：拍板 `store` 独立品牌名与 `applicationId`/`bundleID`；在 Gradle/KMP 落地 `edition`（`pure`/`store`/`plus`）与 `-PenableEngineBridge` 开关；接入 `feature/setting` 引擎配置与作品一键入队 UI。
3. **阶段 2**：建立 `web/` 商店隐私政策与支持页、`store` 签名 Secrets 与 Google Play/App Store Connect 流程、`sdk-vX.Y.Z` OIDC 发布流水线、桌面 `sidecar` 单文件与包管理器自动化 PR。
4. **实验轨道**：独立分支启动 `Chaquopy 17+ / Python 3.13+` 可行性与 16 KB 页对齐验证。
