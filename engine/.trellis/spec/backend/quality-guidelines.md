# 后端质量门禁与现存待修缺陷台账

## 1. 强制门禁
- 依赖由根级 `pyproject.toml` 与 `uv.lock` 统一锁定。
- 全仓 CI 矩阵：`ruff check`（后续扩 `ruff format --check`、`mypy`/`pyright`）、`scripts/check_docs_i18n.py`、`pytest`（后续扩 PostgreSQL/MySQL 容器测试与覆盖率门槛）、`uv build --wheel`。
- **笛卡尔矩阵规划**：PR 门禁与 Release 全平台 App 笛卡尔矩阵（OS × Arch × Layer × Channel）以及独立重型推理插件矩阵见 [cartesian-release-matrix.md](../../research/cartesian-release-matrix.md)。
- **闭环红线**：所有入库模块必须具备真实调用链与自动化单测；状态机写入 `downloaded` 前必须校验真实内容完整落盘。

## 2. 现存代码待按本 Spec 修复项（如实登记，后续逐 PR 闭环）
1. `download/jobs.py` 硬编码 `PixivAdapter` → 改平台注册表动态分派。
2. `download/worker.py`：改为 `asyncio.Semaphore` 真并发；修复小说写 0 字节空 `.txt`；消费 `postproc_queue`；分离 404 与 `dead`；目录名带画师名并支持改名合并；接入 `rules/scope.py` 与 `net/channel.py`。
3. `postproc/novel_epub.py`：改用成熟库 `ebooklib`，支持封面进 OPF 与多语言 `<dc:language>`，接入主流程。
4. `accounts/vault.py`：移除 XOR 与 `plain:` 回退，升级 `keyring` + AEAD Fail-Closed。
5. `server/app.py`：迁至 `/api/v1/*` 与 `/upstream/pixiv/*` 双轨前缀、请求级会话关闭、CORS 白名单、统一错误体、远程 Token 鉴权、版本号动态读取。
6. `cli/main.py`：解除对 `PixivAdapter` 的直连，补齐 `--json`、`monitor`、`postproc`、`daemon` 与 `rules retroactive`。
7. `storage/`：接入 Alembic 迁移并新增 `cloud_status` 与页级墓碑表，随后并入 `[preference]` 模型。
