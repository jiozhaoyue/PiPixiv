# 路线图与当前状态

[English](../en/roadmap.md) · [完整产品需求](../../.trellis/spec/guides/product-requirements.md) · [笛卡尔矩阵 CI](../../.trellis/research/cartesian-release-matrix.md)

## 当前状态

- 已完成：`src/` 标准布局迁移、清理历史子工程与误入库抓图、移除实测失效的刷新凭证分支、落盘 mini-trellis 持久规范与双语文档对等性门禁、`uv.lock` 与全仓 CI。
- 已完成历史调研整理：同构客户端候选对比、AMD ROCm（MIGraphX EP）/ DirectML / 外接推理方案、笛卡尔矩阵构建蓝图、生态标杆分工沉淀（均位于 `.trellis/research/`）。
- 已锁定唯一客户端上游基座：**`darriousliu/PiPixiv`**（单仓整并形态，根目录保持上游 Kotlin/CMP 工程并保留 `upstream` 只读追踪，引擎收敛于 `engine/`）；已彻底移除临时手写 `apps/webui/index.html`。
- 已完成：**P1 核心引擎闭环加固**（平台注册表动态分派、真并发 `Semaphore` worker 与任务控制、404 与死信分离、Pixiv `/webview/v2/novel` 正文抓取与 `ebooklib` EPUB 3、`postproc_queue` 真实消费、AEAD/keyring Fail-Closed 保险库、双轨 `/api/v1/*` + `/upstream/pixiv/*` + 统一错误体 + CORS 白名单 + 远程 Bearer 鉴权、Alembic 迁移与 `pixall db upgrade|current`、`upstream`/`jobs` 401 token 轮换回写与 `last_refresh_at` 修复、SQLite WAL + `busy_timeout`、`fanbox` HTTP 404/429 异常分类、强类型 Pydantic `response_model` 与 `engine/openapi.json` 静态导出、`library_list` SQL `EXISTS` 分页与 `total`/N+1 修复、规则单条 CRUD 与 `/api/v1/events` 轮询兜底、以及物理快照 `apply_update` 页文件与目录同步修复）。
- 外部采集库委托评估已完成（见 `.trellis/research/adapter-delegation-eval.md`）：保留 `httpx` 异步 `api_app.py` 作为透传与并发核心，`gallery-dl`（Codeberg 活跃，21k+★）留作 P2 长尾站点可选子进程后端。

## 后续里程碑（App 优先 + 反造轮子）

1. **在根目录 `PiPixiv` 客户端对接 `engine/openapi.json`**：通过 OpenAPI 生成 Kotlin 胶水层接入 `/api/v1/*` 与 `/api/v1/ws/events`（需先对齐客户端 UI/双模配置交互）。
2. **P2 笛卡尔矩阵 CI 与全内容源**：全平台 App 矩阵（Windows/Linux/macOS/Android/iOS/Web）与 Docker 多架构自动发布、FANBOX 全形态（含可选 `gallery-dl` 子进程后端）、Ugoira 精确转码、物理快照与改名合目录、调度/通知/批量关注/`monitor`。
3. **P3 AMD ROCm 与外接推理 + 扩展源**：`[preference]` 可选模块（Linux MIGraphX EP / Windows DirectML EP / 外接 HTTP 推理节点）、Sketch/BOOTH/Danbooru、WebDAV/自建多端同步。
