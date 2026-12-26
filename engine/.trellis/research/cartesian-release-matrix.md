# 笛卡尔矩阵构建产物与 CI 规划（App 优先）

> 目标：公开后以 **App 形态为第一优先级交付物**，CLI/库/Docker 作为同构核心引擎的配套产物，通过标准化笛卡尔矩阵 CI 自动化产出、校验与发布至 GitHub Releases。

## 1. 笛卡尔矩阵维度定义

| 维度 | 取值 |
|---|---|
| **OS** | `linux`、`windows`、`macos`、`android`、`ios`、`web` |
| **Arch** | `x64`、`arm64`（Android: `arm64-v8a`、`armeabi-v7a`；Docker: `linux/amd64`、`linux/arm64`） |
| **Layer** | `core`（Python 引擎包/单文件/Docker）× `client`（选定唯一同构 App 基座构建）× `inference`（按需外部插件：`migraphx` / `directml` / `cpu`） |
| **Channel** | `dev`（PR 快速校验）/ `nightly` / `release`（打 tag 最小步长发版触发全矩阵） |

## 2. Release 产物矩阵（公开下载面）

| 平台 | 架构 | 主交付产物（App 优先） | 核心引擎配套产物 |
|---|---|---|---|
| **Windows** | `x64` / `arm64` | 安装包（`.exe` / `.msi`）+ 便携包（`.zip`） | `pixall-windows-<arch>.exe` |
| **Linux** | `x64` / `arm64` | `AppImage` + `.deb` / `.tar.gz` | `pixall-linux-<arch>.tar.gz` |
| **macOS** | `arm64` / `x64` | `.dmg`（未签名需在文档注明绕行，后续接公证密钥） | `pixall-macos-<arch>.tar.gz` |
| **Android** | `arm64-v8a`（主）/ `universal` | `.apk`（GitHub Release 直装，预留 F-Droid 元数据） | 内嵌或外接远程引擎（由探针定案） |
| **iOS** | `arm64` | 未签名 `.ipa`（供自签侧载，CI 仅构建不上传商店） | 远程引擎模式为主 |
| **Web / PWA** | 平台无关 | 同构基座编译静态包（`.zip` + 可挂 `pixall serve`） | 由 Docker 镜像直接承载 |
| **跨平台 Server / Lib** | `any` / `amd64+arm64` | — | PyPI wheel/sdist + GHCR 多架构 Docker 镜像（`server` / `sentry`） |

## 3. 分层 CI 流水线（控制耗时与配额）

1. **PR 快速门禁（`ci.yml`，每次 push/PR，目标 < 3 min）**：
   - `ruff check` + `ruff format --check`
   - `scripts/check_docs_i18n.py`（双语对等 + 禁本机路径）
   - `pytest`（核心单测 + 三后端中 SQLite 默认，PG/MySQL service container 集成）
   - 唯一客户端基座的静态检查/单测/i18n 词典对等性校验
   - `uv build --wheel` 打包 sanity
2. **全平台 App 矩阵（`release.yml`，打 `v*` tag 或手动 `workflow_dispatch`）**：
   - 并行 `strategy.matrix` 生成上表全量 OS × Arch 产物
   - `fail-fast: false`（单个冷门架构失败不阻断主流平台产物）
   - 生成 `SHA256SUMS.txt` 与 SPDX SBOM / provenance 校验
   - 自动汇总 Release Notes（中英双语）
3. **重型推理插件矩阵（`inference-wheels.yml`，独立按需触发）**：
   - 与主 App 产物**彻底解耦**，不撑爆主包体积（ROCm/MIGraphX、DirectML、模型权重均按需安装或外接节点加载）。

## 4. 体积与签名边界

- 产物体积预算写入 CI 校验（超阈值直接告警或失败）：主 wheel < 5 MB；核心单文件 CLI < 40 MB；App 包不内嵌模型权重与完整 ROCm 运行时。
- 发布签名密钥（Android keystore、macOS Developer ID、Windows Authenticode）一律通过 GitHub Secrets 注入；缺失时自动产无签名开发包并在 Release 说明明确标注，绝不提交密钥入库。
