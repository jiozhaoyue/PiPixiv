# 架构总览

[English](../en/architecture.md) · [详细规范](../../.trellis/spec/guides/architecture.md)

PixAll 采用标准 Python `src-layout` 单仓全形态设计，**App 形态为公开主交付优先级**：

- `src/pixall/`：唯一核心业务包（适配器注册表、账号池、下载、规则、后处理、存储、配置、可选 `[preference]`）。
- 唯一客户端（外部独立 fork）：[`darriousliu/PiPixiv`](https://github.com/darriousliu/PiPixiv)（`<repo_root>/darriousliu-fork/PiPixiv`，`upstream` 只读同步），严禁仓内嵌套 `.git` 或维护第二套前端。
- `.trellis/spec/` & `.trellis/research/`：mini-trellis 持久规范与已整理的历史调研（AMD ROCm/MIGraphX、笛卡尔矩阵 CI、生态标杆沉淀）。
- `tests/`：单元与集成测试。
- `research/`：2,420 仓原始登记册、深度档案与调研工具链。

同一仓库通过配置切换部署角色：`standalone`（本机 / 离线 Android）、`server`（NAS / 云服务器 Docker 7×24）、`sentry`（VPS 轻量轮询）、`worker-gpu`（AMD Linux MIGraphX / Windows DirectML / 外接 HTTP 推理节点）。
