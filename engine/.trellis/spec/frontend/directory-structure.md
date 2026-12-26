# 前端目录结构与唯一上游基座

> **已锁定基座**：**[`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)**（Kotlin Multiplatform + Compose Multiplatform，Apache-2.0）。
> **仓群落点**：采用单仓整并形态，上游 `PiPixiv` 客户端位于仓库根目录（`upstream` 只读追踪），PixAll 引擎收敛于 `engine/`，**不维护第二套自写界面**（原临时 `apps/webui/index.html` 已彻底移除）。

所有平台交互与风格均遵循 `PiPixiv` 原生规范，通过 `engine/openapi.json` 自动生成的 API 客户端对接 `/api/v1/*` 与 `/api/v1/ws/events`。
