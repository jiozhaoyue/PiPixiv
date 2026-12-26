# PixAll Documentation Home

[简体中文](../zh/index.md) · [mini-trellis Specs](../../.trellis/spec/guides/index.md)

Welcome to the PixAll user documentation. This directory mirrors `docs/zh/` 1:1, verified automatically in CI by `scripts/check_docs_i18n.py`.

## Navigation

- [Architecture Overview](architecture.md) — Single-repo deployment roles, layout, dual-track API, and invariants
- [Network & OAuth](network-and-oauth.md) — Proxy reachability, OAuth signing headers, and token rotation notes
- [Client & Upstream Fork](client.md) — Single `darriousliu/PiPixiv` fork architecture and engine boundary
- [Roadmap & Status](roadmap.md) — Current baseline, tracked defects, and phased milestones

## Quick Commands

```bash
uv sync --extra dev
uv run pytest tests -q
uv run ruff check src tests scripts
uv run python scripts/check_docs_i18n.py
```
