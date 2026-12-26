# 日志规范

1. 使用标准库 `logging`（模块级 `logger = logging.getLogger(__name__)`），严禁核心层直接 `print`。
2. 关键链路（发现、过滤、入队、下载、校验、刷新、熔断、后处理）携带统一 `batch_id` / `job_id` / `request_id` 便于排障追踪。
3. 严禁记录完整请求头中的 `Authorization`、`Cookie` 与 token 原文；错误响应截断至安全摘要长度。
4. CLI `--json` 模式下业务数据走 `stdout`，日志与诊断信息一律走 `stderr`。
