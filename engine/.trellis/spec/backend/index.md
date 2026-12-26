# 后端规范总览（Backend Spec Index）

| 文档 | 职责 |
|---|---|
| [directory-structure.md](directory-structure.md) | `src/pixall/` 模块分层与目标演进清单 |
| [database-guidelines.md](database-guidelines.md) | 三后端 ORM、`sidecar` 冲突仲裁、双状态机与页级墓碑锁 |
| [crawler-and-accounts.md](crawler-and-accounts.md) | 适配器注册表、账号池、串行刷新、网络实测与熔断 |
| [api-contract.md](api-contract.md) | 双轨 API（`/upstream/pixiv/*` + `/api/v1/*`）、错误体、会话与鉴权 |
| [error-handling.md](error-handling.md) | 异常分层、404 云端删除与死信隔离 |
| [security-guidelines.md](security-guidelines.md) | Fail-Closed AEAD/keyring 保险库、日志脱敏与公开仓隐私红线 |
| [logging-guidelines.md](logging-guidelines.md) | 结构化日志、批次 ID 追踪与禁回显字段 |
| [quality-guidelines.md](quality-guidelines.md) | 严格闭环门禁、CI 矩阵与现存待修缺陷台账 |
