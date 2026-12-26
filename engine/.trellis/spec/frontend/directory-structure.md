# 前端目录结构与唯一上游基座

> **已锁定基座**：**[`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)**（Kotlin Multiplatform + Compose Multiplatform，Apache-2.0）。
> **仓群落点**：独立 fork 置于 `<repo_root>/darriousliu-fork/PiPixiv`（`upstream` 只读拉取，暂不脱离上游关系），本仓库**不存放前端源码或第二套自写界面**（原临时 `apps/webui/index.html` 已彻底移除）。

所有平台交互与风格均遵循 `PiPixiv` 原生规范，通过自动生成的 API 客户端对接 `src/pixall/` 的 `/api/v1/*` 与 `/api/v1/ws/events`。
