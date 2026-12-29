# PixAll Client & Upstream Fork Guide

[简体中文](../zh/client.md) · [Frontend Spec](../../.trellis/spec/frontend/index.md) · [Candidate Comparison](../../.trellis/research/frontend-upstream-candidates.md)

PixAll does not hand-roll a frontend or maintain disparate per-platform UIs. All desktop and mobile UX converges on one upstream base: **[`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)** (Kotlin Multiplatform + Compose Multiplatform, Apache-2.0).

## Layout Policy

- **Single-repo layout**: This fork (`jiozhaoyue/PiPixiv`) keeps the upstream `darriousliu/PiPixiv` Kotlin/Compose Multiplatform codebase intact at the repository root (with read-only `upstream` tracking upstream fixes), while the entire PixAll headless Python engine, tests, bilingual docs, `.trellis/` specs, and gate scripts live under the self-contained `engine/` subdirectory (`engine/LICENSE` stays GPL-3.0-or-later; root `LICENSE` stays upstream Apache-2.0).
- Root `.github/workflows/engine-ci.yml` watches `engine/**` independently without modifying upstream workflows. No separate repo or second hand-rolled frontend is maintained.

## Responsibility Split

- **PiPixiv fork (App shell)**: Browsing, search, rankings, Ugoira playback, novel reader with AI translation, direct connect/ECH, multi-account switching, 13 languages (including English and Chinese), dark theme, and native multi-platform installers.
- **PixAll core (`src/pixall/`, headless engine / sidecar / remote server)**: 10+ account pool with serial refresh, FANBOX/Sketch/BOOTH/Danbooru, scoped mechanical rules and retroactive audits, snapshots and creator rename merges, Ugoira transcoding and `ebooklib` EPUB series merging, scheduler/notify/`monitor`, SQLite/PG/MySQL storage, and AMD ROCm (MIGraphX EP) / DirectML / remote HTTP GPU inference.

## Integration & Releases

- The client consumes `pixall serve` (`/api/v1/*` + `/api/v1/ws/events`) via a generated typed client, switching seamlessly between local sidecar and remote server + Bearer Token.
- See [cartesian-release-matrix.md](../../.trellis/research/cartesian-release-matrix.md) for the Cartesian release CI blueprint.
