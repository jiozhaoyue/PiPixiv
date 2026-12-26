# Roadmap & Current Status

[简体中文](../zh/roadmap.md) · [Product Requirements](../../.trellis/spec/guides/product-requirements.md) · [Cartesian Matrix CI](../../.trellis/research/cartesian-release-matrix.md)

## Current Status

- Completed: standard `src/` layout migration, removal of obsolete subprojects and mistakenly committed captures, removal of broken refresh credentials, mini-trellis specs, bilingual docs parity gate, `uv.lock`, and full-repo CI.
- Consolidated research under `.trellis/research/`: isomorphic client base comparison, AMD ROCm (MIGraphX EP) / DirectML / remote inference design, Cartesian release matrix CI blueprint, and ecosystem synthesis.
- Locked single upstream client base: **`darriousliu/PiPixiv`** (independent fork keeping upstream history); removed the temporary hand-rolled `apps/webui/index.html`.
- Completed: **P1 Core Engine Hardening** (dynamic platform registry, true async `Semaphore` workers with job controls, 404 vs dead-letter separation, Pixiv `/webview/v2/novel` text fetching with `ebooklib` EPUB 3, real `postproc_queue` consumer, Fail-Closed AEAD/keyring vault, dual-track `/api/v1/*` + `/upstream/pixiv/*` + unified error envelope + explicit CORS allowlist + remote Bearer auth, Alembic migrations and `pixall db upgrade|current`).
- Full checks passing (`107 passed, 2 skipped`), `ruff`, `check_docs_i18n.py`, and `uv build --wheel` all green.

## Next Milestones (App-First & Reuse-First)

1. **Stand up the `PiPixiv` fork & OpenAPI glue**: Connect `<repo_root>/darriousliu-fork/PiPixiv` to `src/pixall/` via generated clients for `/api/v1/*` and `/api/v1/ws/events`.
2. **P1 Core Hardening**: Dynamic platform registry, true async download workers, 404 vs dead-letter separation, real novel fetching + `ebooklib` EPUB, `postproc_queue` consumer, AEAD/keyring vault, `/api/v1/*`, and Alembic migrations.
3. **P2 Cartesian Matrix CI & Full Sources**: Automated OS × Arch App releases (Windows/Linux/macOS/Android/iOS/Web) + multi-arch Docker, full FANBOX support, precise Ugoira transcoding, snapshots & rename merges, scheduler/notify/batch-follow/`sentry`.
4. **P3 AMD ROCm / Remote Inference & Expansion**: Optional `[preference]` (Linux MIGraphX EP / Windows DirectML EP / remote HTTP GPU node), Sketch/BOOTH/Danbooru, and WebDAV/self-hosted sync.
