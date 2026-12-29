# PixAll

[简体中文](docs/zh/index.md) · [English](docs/en/index.md) · [Spec (mini-trellis)](.trellis/spec/guides/index.md)

---

## 简体中文

**PixAll** 是一个跨平台 Pixiv 生态全能引擎：单一 Python 核心库（`src/pixall/`）驱动 CLI、HTTP+WebSocket 服务、`monitor` 轻量巡检子命令与可选 AMD/外接 GPU 偏好模块（`[preference]`）；**App 主客户端**收敛于唯一独立上游 fork [`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)（Compose Multiplatform，Apache-2.0），严禁自写异构多套前端。

- **彻底零历史兼容**：全新数据库 Schema、单一 `{placeholder}` 命名模板与版本化 `/api/v1/*` 契约。
- **单仓全形态**：支持本机直跑、NAS/云服务器 Docker 7×24、VPS 轻量 `monitor`、独立 GPU 算力节点与 Android 双模。
- **App 优先 + 反造轮子**：客户端基于 `PiPixiv` fork 保持上游关系并按笛卡尔矩阵打包发布。
- **持久规范真源**：项目采用 **mini-trellis** 架构，全部权威需求、架构与工程门禁收敛于 [`.trellis/spec/`](.trellis/spec/guides/index.md)。

### 快速开始

```bash
uv sync --extra dev
cp pixall.example.toml pixall.toml
uv run pixall version
uv run pixall serve
```

---

## English

**PixAll** is a cross-platform Pixiv ecosystem engine: a single Python core library (`src/pixall/`) powers the CLI, HTTP+WebSocket server, lightweight `monitor` subcommand, and optional AMD/remote GPU preference module (`[preference]`). The **primary App client** converges on one independent upstream fork, [`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv) (Compose Multiplatform, Apache-2.0), with zero hand-rolled disparate frontends.

- **Zero legacy compatibility**: Clean-slate schema, single `{placeholder}` naming DSL, and versioned `/api/v1/*` API contract.
- **Full-spectrum deployment**: Standalone desktop, NAS/cloud Docker 24×7 server, lightweight VPS `monitor`, dedicated GPU preference worker, and dual-mode Android app.
- **App-first & reuse-first**: Native fork synced with upstream `PiPixiv` and packaged via a Cartesian release matrix.
- **Single source of truth for specs**: Managed via **mini-trellis** under [`.trellis/spec/`](.trellis/spec/guides/index.md).

### Quick Start

```bash
uv sync --extra dev
cp pixall.example.toml pixall.toml
uv run pixall version
uv run pixall serve
```

---

## License

[GPL-3.0-or-later](LICENSE)
