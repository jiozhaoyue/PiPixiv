# HTTP 与 WebSocket API 契约（目标定案）

## 1. 双轨路由划分
- **浏览态官方透传**：
  - `GET /upstream/pixiv/{path}` — 原样透传 app-api GET（白名单前缀），仅将 `pximg` 绝对 URL 改写为 `/pximg/`。
  - `POST /upstream/pixiv/{path}` — 仅放行 `WRITE_ALLOWED` 白名单写端点（收藏/关注/评论）。
  - `GET /pximg/{path}` — 图片反代，自动附带防盗链 `Referer`。
- **引擎态强契约**：
  - 统一挂在 `/api/v1/` 前缀（`/api/v1/accounts`、`/api/v1/jobs`、`/api/v1/rules`、`/api/v1/library`、`/api/v1/preference`、`/api/v1/status`、`/api/v1/events`、`/api/v1/ws/events`）。
  - 支持任务级控制：`POST /api/v1/jobs/{id}/pause|resume|cancel|retry|pardon`。
  - 支持规则单条 CRUD：`GET /api/v1/rules`、`POST /api/v1/rules`、`DELETE /api/v1/rules/{rule_id}`，导入导出格式错误统一返回 HTTP `400`。
  - 全部 `/api/v1/*` 路由均声明强类型 Pydantic `response_model`（禁止裸 `schema: {}`），并由单测强制校验与 `engine/openapi.json` 零漂移。

## 2. 强约束
- **统一错误体**：`{"code": str, "message": str, "detail": any, "request_id": str}`。
- **CORS**：默认仅允许同源或配置显式白名单，禁止生产/远程模式配置 `allow_origins=["*"]`。
- **远程鉴权**：监听非回环地址或 `server` 部署角色时，必须启用 Bearer API Token 鉴权。
- **契约产物**：可通过 `pixall openapi --output openapi.json` 零凭据导出 OpenAPI 3.1 规范（已落盘 `engine/openapi.json` 并由单测校验零漂移）。
