# PixAll 客户端与上游 Fork 说明

[English](../en/client.md) · [前端规范](../../.trellis/spec/frontend/index.md) · [选型记录](../../.trellis/research/frontend-upstream-candidates.md)

PixAll 不自写前端，也不按平台分叉维护多套界面。全部桌面与移动端体验收敛至唯一上游基座：**[`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)**（Kotlin Multiplatform + Compose Multiplatform，Apache-2.0）。

## 组织方式

- 当前采用**单仓整并形态**：本仓库 `jiozhaoyue/PiPixiv` 根目录原样保留 `darriousliu/PiPixiv` Kotlin/Compose Multiplatform 工程（`upstream` 只读拉取上游更新）；PixAll 无头 Python 引擎、测试、双语文档、`.trellis/` 规范与门禁脚本全部收敛于自包含子目录 `engine/`（`engine/LICENSE` 保留 GPL-3.0-or-later，根目录 `LICENSE` 保留上游 Apache-2.0）。
- 根目录 `.github/workflows/engine-ci.yml` 独立监听 `engine/**`，不改动上游 workflows；不再在仓外拆双仓维护，也不保留第二套手写前端。

## 分工边界

- **PiPixiv fork（App 本体）**：浏览、搜索、榜单、动图播放、沉浸小说阅读与 AI 翻译、直连/ECH、多账号登录切换、13 种语言（含中英双语）、深色主题与全平台原生安装包。
- **PixAll 核心（`src/pixall/`，无头引擎 / Sidecar / 远程服务）**：10+ 账号池与串行刷新、FANBOX / Sketch / BOOTH / Danbooru、机械黑白名单与回溯、物理快照与画师改名合目录、Ugoira 高精度转码与 `ebooklib` EPUB 系列合并、调度通知/`monitor`、三后端数据库、以及 AMD ROCm（MIGraphX EP）/ DirectML / 外接 HTTP GPU 推理。

## 对接与构建

- 客户端通过自动生成的强类型 API 客户端对接 `pixall serve`（`/api/v1/*` + `/api/v1/ws/events`），支持本机 Sidecar 或远程服务器地址 + Bearer Token。
- 笛卡尔矩阵构建与发布规划见 [cartesian-release-matrix.md](../../.trellis/research/cartesian-release-matrix.md)。
