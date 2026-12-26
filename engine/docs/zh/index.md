# PixAll 文档首页

[English](../en/index.md) · [mini-trellis 规范真源](../../.trellis/spec/guides/index.md)

欢迎阅读 PixAll 用户文档。本目录与 `docs/en/` 保持 1:1 镜像，由 `scripts/check_docs_i18n.py` 在 CI 中自动校验。

## 导航

- [架构总览](architecture.md) — 单仓全形态、目录结构、双轨 API 与核心不变量
- [网络与 OAuth 接入](network-and-oauth.md) — 代理可达性、OAuth 签名头与令牌轮换实测结论
- [客户端与上游 Fork](client.md) — 唯一基座 `darriousliu/PiPixiv` 独立 fork 与引擎分工
- [路线图与当前状态](roadmap.md) — 已跑通能力、现存待修缺陷与分期里程碑

## 快速命令

```bash
uv sync --extra dev
uv run pytest tests -q
uv run ruff check src tests scripts
uv run python scripts/check_docs_i18n.py
```
