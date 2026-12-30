# Pixiv 客户端基底、解耦引擎与自由软件路线交接文档（供下会话讨论）

> **最新状态（2026-12-30）**：本文档 §6 所列战略分叉与学习流程 `/grill-me` 已全部完成拍板，唯一权威规格见 [docs/rfcs/architecture-and-learning-spec.md](rfcs/architecture-and-learning-spec.md)（`Status: Accepted`），下会话执行入口见 [docs/handoff-three-repo-execution-plan.md](handoff-three-repo-execution-plan.md)。

> 生成时间：2026-12-30
> 用途：沉淀本会话已核实的一手事实、已废止旧口径、待拍板战略分叉与下会话待 Grill 学习流程清单。
> 前序废止档案：[docs/rfcs/ci-distribution-matrix.md](rfcs/ci-distribution-matrix.md)（`Status: Superseded`）、[docs/handoff-ci-distribution.md](handoff-ci-distribution.md)（已标注作废）。

---

## 1. 本会话已锁定的核心前提

1. **自由软件运动为先**：主干协议、功能与分发渠道优先服务自由软件社区（F-Droid / IzzyOnDroid / Obtainium / GitHub・Codeberg Releases / 自托管包管理源 / AltStore・SideStore `apps.json`），主干零功能裁切、拒绝为迎合闭源商业商店做自我阉割。
2. **目标移动设备基准**：目标 Android 手机全部为 **Android 16 (API 36)+**。
3. **砍掉笛卡尔矩阵**：废除旧 `ci-distribution-matrix.md` 中的六轨笛卡尔矩阵、`store` 商业商店分级硬锁轨与 `plus-embedded` 实验分支膨化。
4. **工程目标与体验目标**：
   - 工程端：低侵入跟随上游客户端维护、解耦可替换爬虫引擎、独立跨端推理与偏好学习模块（支持 CPU / 手机 / 桌面 GPU，含轻量常驻与类似 JEV 的多模态 logit 决策模型）。
   - 体验端：一体化 App 感知（无需切窗口）、内置下载器与引擎下载并存可随时切换、**随文件夹走的便携包**（零散落系统目录）。
5. **沉没成本清零**：允许推翻或重切旧进度，以白纸评估为准。

---

## 2. 一手事实白纸对照：`Pixeval` 对比 `PiPixiv`（2026-12-30 实测）

| 维度 | `Pixeval/Pixeval` | `darriousliu/PiPixiv` |
|---|---|---|
| 星标 / Fork / 活跃 | 3,220★ / 209 forks / 2026-12-12 推送 | 379★ / 16 forks / 2026-12-30 推送 |
| 许可证 | `GPL-3.0`（与当前 `engine/` `GPL-3.0-or-later` 同族，无单向重许可摩擦） | `Apache-2.0`（可单向并入 `GPL-3.0-or-later` 分发；向原上游回提 PR 需维持 `Apache-2.0` 补丁边界） |
| 技术栈 | .NET 11 + Avalonia（Win / macOS / Linux / Android / iOS） | KMP + Compose Multiplatform（Win / macOS / Linux / Android / iOS） |
| 移动端实测下限 | `main` README 写 API 36；**源码 `src/Pixeval.Android/Pixeval.Android.csproj:9` 实测写 `SupportedOSPlatformVersion=24`（Android 7.0+）**；`Pixeval.iOS.csproj:58` 写 iOS 13.0+（两处均满足 Android 16+） | Android 8.0+；iOS 18.0+ |
| 插件 / 扩展体系 | 内置 `IDownloaderExtension`、`IImageTransformerCommandExtension`、`ITextTransformerCommandExtension` 与格式扩展（`Pixeval.Extensions` MIT，5★，2026-07-18 推送；`ExtensionService.cs` 加载 `.dll`/`.so`/`.dylib`，但移动端仍受 W^X 与签名限制）；`Pixeval.Desktop.csproj:96-97` 开启 `EnableMcp=true` + `PublishAot=true`；同组织另有 `Mako`（13★）、`Misaki`、`Imouto` | 无原生动态库插件槽位，需挂薄 HTTP/WS 适配器；已内置 `native/manga-vision/`（纯 Kotlin ONNX Runtime + Core ML + 清单校验 ZIP 模型导入）、`common/ai` 与 ECH 免代理直连 |
| 最新发行资产 | `5.1.1`（2026-11-26）共 36 资产：原生含 Win/macOS 多架构 **`Portable.zip`**、Linux x64/arm64 `AppImage`、Android arm64/x64 APK、Velopack 增量更新、`SHA256SUMS.txt` | `v2.9.3`（2026-12-28）共 7 资产：Android default/foss APK、iOS IPA、Linux deb/AppImage、macOS arm64 DMG、Win x64 MSI（桌面便携包需补做） |
| 自由软件商店现状 | 未见 F-Droid 上架记录；自带 Homebrew Tap | 已上架 F-Droid（可复现构建、零遥测 FOSS 变体）+ SideStore/AltStore IPA 源 |
| 多语言现状 | 集中于 `Pixeval.I18N` | 13 种语言 + 自动校验脚本 |
| 当前仓侵入度 | 切换需重做客户端薄壳 | 本地 `jiozhaoyue/PiPixiv`（`upstream/master...HEAD` 领先 25 提交），既有业务代码已提交部分仅改 3 处共 9 行 |

**未核验项**：`Pixeval/Pixeval` 在微软商店上架的具体额外授权方式尚未读其协议全文确认，不做臆测。

---

## 3. 拟议三仓全景结构（低侵入、绝对跨平台、可替换）

> 注：以下为拟议自由软件仓库逻辑划分，命名待下会话最终拍板。

```text
上游只读依赖（紧跟上游、零造客户端轮子）
  ├── Pixeval/Pixeval 或 darriousliu/PiPixiv
  └── 开源模型权重仓（WD14 / OpenCLIP / JEV 类 GGUF，如 IntelligenceLab/Jev-Vision-0.8B）

自有自由软件仓库全景（统一 GPL-3.0-or-later 路线）
  ├── <base>-pixall     低侵入薄壳客户端（仅挂极薄入口、HTTP/WS 桥接、portable.marker 根锚点、下载器并存开关）
  ├── pixall-engine     独立无头爬虫/库存中枢（多账号池、规则过滤、软删墓碑、去重、sidecar/XMP、导出、CLI/Server/MCP + contracts/ 内聚 openapi.json 与 module.json）
  └── pixall-vision     跨端打标与偏好学习（轻轨：量化 ONNX/Core ML + CPU 秒级评分头；重轨：llama.cpp/DirectML/MIGraphX 挂载 JEV 类多模态 logit 决策模型与 OpenCLIP 向量；零权重入代码仓）
```

- **端侧推理核验事实**：`IntelligenceLab/Jev-Vision-0.8B` 为 `Qwen/Qwen3.5-0.8B` 全参微调（`image-text-to-text`，`license: other`），共享视觉上下文直接读取候选选项 logit 输出校准概率；存在社区 GGUF 量化版供 `llama.cpp` 本地运行。

---

## 4. 随文件夹走的便携包布局与极简打包策略

### 4.1 单一根锚点（Portable Marker）

路径解析优先级：`环境变量显式覆盖` → `程序同级（macOS .app / Linux AppImage 取包外同级目录）存在 portable.marker` → `系统标准目录`。

```text
App-Portable/
├── portable.marker
├── app/                   # 客户端可执行体
├── data/                  # 配置、数据库、加密凭据、缓存、日志
├── library/               # 默认下载图库与 sidecar 元数据
└── modules/
    ├── crawler/           # 可选：pixall-engine 独立包 + module.json
    └── models/            # 可选：.ort / .gguf / 词表清单包（按 SHA-256 校验挂载）
```

### 4.2 极简产物形态（取消笛卡尔矩阵）

1. **主客户端安装包**（每平台 1 套，默认零重型权重，走 GitHub/Codeberg Releases、F-Droid/IzzyOnDroid、Obtainium、AltStore/SideStore 源、Flatpak/AppImage/AUR/Homebrew/Scoop）。
2. **桌面随文件夹走便携包 + 独立模块包**（`Client-Portable.zip` + 独立 `pixall-engine` 包 + 清单式按需导入模型包）。

---

## 5. 商业闭源商店对自由软件分发的客观影响

| 渠道 | 客观条款影响 | 主干态度 |
|---|---|---|
| **Apple App Store** | EULA 与 DRM 施加额外再分发限制，直接冲突 `GPL-3.0` 第 10 条；严禁运行时下载执行动态代码；审查 R-18 与下载器 | 保持主干零妥协，仅作客观记录 |
| **Microsoft Store** | 标准开发者协议将 GPLv3/AGPLv3/LGPLv3 列为 Excluded Licenses（排除协议） | 保持主干零妥协，仅作客观记录 |
| **Google Play** | 严审 R-18 内容、批量抓取下载器与动态下发可执行体 | 保持主干零妥协，仅作客观记录 |
| **F-Droid / IzzyOnDroid / Obtainium / GitHub・Codeberg / AltStore・SideStore 源 / 系统包管理器** | 完全兼容 `GPL-3.0` / `AGPL-3.0`，支持可复现构建、零 DRM、零功能审查 | 全平台主分发阵地 |

---

## 6. 下会话待讨论与 `/grill-me` 清单

1. **最终锁定基底客户端**：`Pixeval/Pixeval`（`GPL-3.0` 同族 + 现成插件槽位/MCP/Booru + 原生多架构 `Portable.zip`）或 `darriousliu/PiPixiv`（F-Droid 移动标杆 + 13 语 + 既有纯 Kotlin ONNX/Core ML 底座）。
2. **最终锁定仓库切分**：3 仓（`client-fork` + `pixall-engine` + `pixall-vision`）或 2 仓（`client-fork` + `pixall-engine` 合并视觉模块）。
3. **产品定位终审**：「对用户一体化 App、对工程解耦双核（Better Pixiv Client + Pluggable Backend Engine with AI）」的精确边界与命名。
4. **学习流程深度 Grill（核心未展开项）**：
   - 开箱即用冷启动方案（零手工打标如何起手）；
   - 小白无感打标信号采集（滑卡 / 停留 / 收藏 / 跳过 / 软删墓碑 / 撤销纠偏）；
   - 偏好模型与召回精排闭环（替代 Pixiv 官方推荐算法、多频道隔离、SM-2 衰减探索防信息茧房）；
   - CPU / 手机 / 桌面独显分层推理调度（轻轨 WD14/蒸馏头 + 重轨 JEV 类 logit 复核 + OpenCLIP 相似找图）；
   - 跨平台开放导出格式（标签权重 / 向量 / 规则集 / JSONL / Parquet / XMP 迁移到其他平台）。
5. **仓内既有在途改动处理**：本仓工作区仍保留 M1 `EngineSettingScreen` 未提交改动（详见 [docs/handoff-m1-local-dev.md](handoff-m1-local-dev.md)），待基底拍板后再决定保留提交、迁出或重构。
