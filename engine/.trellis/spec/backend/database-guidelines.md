# 数据库与本地存储规范

1. **三后端 ORM**：SQLAlchemy 2.x 抽象统一支持 SQLite（默认零依赖）、PostgreSQL（可选 `pgvector`）、MySQL；方言差异收敛在 `storage/`，发布前配套 Alembic 迁移。
2. **文件身份键**：`(platform, creator_id, post_id, page)`；画师本地目录锚定 `creator_id`，画师改名时自动重命名合并旧目录，禁止分裂双目录。
3. **双状态机彻底解耦**：
   - `cloud_status`：`active` | `deleted` | `hidden`（HTTP 404 仅置 `deleted`，本地已下文件保留作绝版归档）。
   - `file_status`：`pending` | `downloading` | `downloaded` | `failed` | `dead`（仅重试超限进 `dead`，通用重试不触碰 `dead`，须显式 `pardon_dead` 特赦）。
4. **页级墓碑锁**：偏好频道中软删除的 `(platform, post_id, page)` 写入墓碑表；自动全量抓取默认永久跳过该页，仅在用户显式解除墓碑时重下。
5. **去重与幂等**：`download_history` 表按 `(platform, post_id, page)` 幂等防重下，并支持可选 `sha256` / `pHash` 拦截换 ID 重传。
6. **Local First 双写**：`author_profile.json` + `works_metadata.json` 与数据库双写；发生冲突时以本地 `sidecar` 为事实源，数据库负责索引与队列。
7. **会话生命周期**：所有 HTTP 请求与后台任务必须使用上下文管理器显式关闭 DB 会话。
