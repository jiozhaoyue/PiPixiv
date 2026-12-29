# Roadmap & Current Status

[简体中文](../zh/roadmap.md) · [Product Requirements](../../.trellis/spec/guides/product-requirements.md) · [Cartesian Matrix CI](../../.trellis/research/cartesian-release-matrix.md)

## Current Status

- Completed: standard `src/` layout migration, removal of obsolete subprojects and mistakenly committed captures, removal of broken refresh credentials, mini-trellis specs, bilingual docs parity gate, `uv.lock`, and full-repo CI.
- Consolidated research under `.trellis/research/`: isomorphic client base comparison, AMD ROCm (MIGraphX EP) / DirectML / remote inference design, Cartesian release matrix CI blueprint, and ecosystem synthesis.
- Locked single upstream client base: **`darriousliu/PiPixiv`** (single-repo layout with upstream Kotlin/CMP project at root and read-only `upstream` remote, while the headless engine lives under `engine/`); removed the temporary hand-rolled `apps/webui/index.html`.
- Completed: **P1 Core Engine Hardening** (dynamic platform registry, true async `Semaphore` workers with job controls, 404 vs dead-letter separation, Pixiv `/webview/v2/novel` text fetching with `ebooklib` EPUB 3, real `postproc_queue` consumer, Fail-Closed AEAD/keyring vault, dual-track `/api/v1/*` + `/upstream/pixiv/*` + unified error envelope + explicit CORS allowlist + remote Bearer auth, Alembic migrations and `pixall db upgrade|current`, `upstream`/`jobs` 401 refresh-token write-back and `last_refresh_at` fix, SQLite WAL + `busy_timeout`, `fanbox` HTTP 404/429 error classification, strongly typed Pydantic `response_model` schemas and static `engine/openapi.json` export, `library_list` SQL `EXISTS` pagination with `total`/N+1 fix, single-rule CRUD and `/api/v1/events` polling fallback, plus physical snapshot `apply_update` page/directory sync fix).
- Completed external adapter delegation evaluation (see `.trellis/research/adapter-delegation-eval.md`): keep async `httpx` `api_app.py` as the relay/concurrency core, and defer `gallery-dl` (active on Codeberg, 21k+ stars) as an optional P2 subprocess backend for long-tail extractors.

## Next Milestones (App-First & Reuse-First)

1. **Connect root `PiPixiv` client to `engine/openapi.json`**: Wire generated Kotlin client bindings for `/api/v1/*` and `/api/v1/ws/events` once the dual-mode UI/settings UX is confirmed.
2. **P2 Cartesian Matrix CI & Full Sources**: Automated OS × Arch App releases (Windows/Linux/macOS/Android/iOS/Web) + multi-arch Docker, full FANBOX support (including optional `gallery-dl` subprocess backend), precise Ugoira transcoding, snapshots & rename merges, scheduler/notify/batch-follow/`monitor`.
3. **P3 AMD ROCm / Remote Inference & Expansion**: Optional `[preference]` (Linux MIGraphX EP / Windows DirectML EP / remote HTTP GPU node), Sketch/BOOTH/Danbooru, and WebDAV/self-hosted sync.
