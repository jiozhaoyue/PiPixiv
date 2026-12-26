# 路线图与当前状态

[English](../en/roadmap.md) · [完整产品需求](../../.trellis/spec/guides/product-requirements.md) · [笛卡尔矩阵 CI](../../.trellis/research/cartesian-release-matrix.md)

## 当前状态

- 已完成：`src/` 标准布局迁移、清理历史子工程与误入库抓图、移除实测失效的刷新凭证分支、落盘 mini-trellis 持久规范与双语文档对等性门禁、`uv.lock` 与全仓 CI。
- 已完成历史调研整理：同构客户端候选对比、AMD ROCm（MIGraphX EP）/ DirectML / 外接推理方案、笛卡尔矩阵构建蓝图、生态标杆分工沉淀（均位于 `.trellis/research/`）。
- 已锁定唯一客户端上游基座：**`darriousliu/PiPixiv`**（独立 fork，暂不脱离上游），已彻底移除临时手写 `apps/webui/index.html`。
- 已完成：**P1 核心引擎闭环加固**（平台注册表动态分派、真并发 `Semaphore` worker 与任务控制、404 与死信分离、Pixiv `/webview/v2/novel` 正文抓取与 `ebooklib` EPUB 3、`postproc_queue` 真实消费、AEAD/keyring Fail-Closed 保险库、双轨 `/api/v1/*` + `/upstream/pixiv/*` + 统一错误体 + CORS 白名单 + 远程 Bearer 鉴权、Alembic 迁移与 `pixall db upgrade|current`）。
- 全量测试通过（`107 passed, 2 skipped`），`ruff`、`check_docs_i18n.py` 与 `uv build --wheel` 均为绿。

## 后续里程碑（App 优先 + 反造轮子）

1. **拉起 `PiPixiv` 独立 fork 并对接 OpenAPI 胶水**：在 `<repo_root>/darriousliu-fork/PiPixiv` 接入 `src/pixall/` 的 `/api/v1/*` 与 `/api/v1/ws/events` 自动生成客户端。
2. **P1 核心引擎闭环加固**：动态平台注册表、真并发 worker、404 与死信分离、小说正文与 `ebooklib` EPUB、消费 `postproc_queue`、AEAD/keyring 保险库、`/api/v1/*` 与 Alembic 迁移。
3. **P2 笛卡尔矩阵 CI 与全内容源**：全平台 App 矩阵（Windows/Linux/macOS/Android/iOS/Web）与 Docker 多架构自动发布、FANBOX 全形态、Ugoira 精确转码、物理快照与改名合目录、调度/通知/批量关注/`sentry`。
4. **P3 AMD ROCm 与外接推理 + 扩展源**：`[preference]` 可选模块（Linux MIGraphX EP / Windows DirectML EP / 外接 HTTP 推理节点）、Sketch/BOOTH/Danbooru、WebDAV/自建多端同步。
