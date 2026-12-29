# Architecture Overview

[简体中文](../zh/architecture.md) · [Detailed Spec](../../.trellis/spec/guides/architecture.md)

PixAll uses a standard Python `src-layout` single-repo design with **App releases prioritized as the primary public deliverable**:

- `src/pixall/`: Single core business package (adapter registry, account pool, downloads, rules, post-processing, storage, config, optional `[preference]`).
- Single client (single-repo layout): [`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv) sits at the repository root (read-only `upstream` remote), while the headless PixAll engine is self-contained under `engine/`, with no nested `.git` clones or second hand-rolled frontend.
- `.trellis/spec/` & `.trellis/research/`: mini-trellis durable specs and consolidated research (AMD ROCm/MIGraphX, Cartesian release matrix CI, ecosystem synthesis).
- `tests/`: Unit and integration tests.
- `research/`: Raw 2,420-repo registry, deep dives, and reusable research scripts.

Deployment roles switch purely via config: `standalone` (desktop / offline Android), `server` (NAS / cloud Docker 24×7), `monitor` (lightweight VPS watcher), and `worker-gpu` (AMD Linux MIGraphX / Windows DirectML / remote HTTP inference node).
