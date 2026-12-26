# 后端目录结构（`src/pixall/`）

```text
src/pixall/
├── core/         # 领域契约与纯函数（ports/dto/naming/scheduling/circuit_breaker/verify/download）
├── adapters/     # 平台适配器（pixiv/fanbox → sketch/booth/danbooru）+ registry 动态分派
├── net/          # httpx 异步、三级通道探测、拟人化限速、pximg Referer/反代
├── accounts/     # 账号池、健康分、串行刷新、PKCE/2FA 登录、批量关注、AEAD/keyring 保险库
├── download/     # 真并发 worker、ingestion、jobs、sidecar、snapshot、dedup(sha256/pHash)、aria2
├── rules/        # 机械黑白名单（三级作用域 + 回溯审计 + 多格式 IO 一格式一模块）
├── postproc/     # 异步消费者队列（ugoira/novel_txt/novel_epub[ebooklib]/xmp/avatar）
├── storage/      # SQLAlchemy 2.x（SQLite/PG/MySQL）+ Alembic 迁移
├── config/       # defaults.toml（唯一默认值源）+ 三层配置合并与热重载
├── schedule/     # 内置常驻调度器 + 声明式工作流预设 + cron 兼容（规划落点）
├── notify/       # 本地桌面 / Telegram / Webhook 通知（规划落点）
├── sync/         # 可选 WebDAV/自建多端历史与规则同步（规划落点）
├── preference/   # 可选 [preference] 模块（多频道/WD14/ONNX/SM-2/LLM/反搜/翻译）
├── server/       # FastAPI 薄壳（/api/v1/* + /upstream/pixiv/* + /pximg/* + WS）
├── cli/          # typer 薄壳（覆盖一切操作 + --json stdout）
└── sentry/       # 轻量账号状态轮询子命令（规划落点）
```

禁止跨层引用：CLI / Server 不得直接 `import` 具体平台适配器；业务代码不得直接写平台 HTTP。
