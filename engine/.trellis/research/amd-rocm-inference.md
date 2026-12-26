# AMD ROCm 与外接 GPU 推理方案

> 目标：**优先适配 AMD GPU（以 RDNA 4 / RX 9060 XT `gfx1200` 16GB 为典型基线）与外接推理节点**，严禁代码假设 CUDA。

## 1. 执行后端优先级矩阵（ONNX Runtime + 统一 `InferenceProvider` 契约）

| 运行环境 | 首选执行提供方（EP） | 关键事实（2025–2026） | 兜底链路 |
|---|---|---|---|
| **Linux（含 WSL2）** | **MIGraphX EP**（`MIGraphXExecutionProvider`） | AMD 官方已在 ONNX Runtime 中**弃用通用 `ROCm EP`**，主线全面转向 **MIGraphX EP**（`--use_migraphx`，AMD 发布对应 ROCm 版本的 manylinux wheel），原生编译优化 RDNA 3/4（含 `gfx1200`） | CPU EP 或外接推理服务 |
| **Windows** | **DirectML EP**（`DmlExecutionProvider`） | 基于 DirectX 12，即插即用适配 AMD RDNA 3/4 显卡，无需完整原生 ROCm 环境 | CPU EP 或外接推理服务 |
| **外接 GPU 节点（跨机/云端/NAS 场景）** | **Remote HTTP 推理适配器**（`remote_http`） | 当主引擎跑在无独显设备（VPS / NAS / Android / 轻量本机）时，通过配置指向独立 GPU 节点（自建 `pixall worker-gpu` 或外部 OpenAI 兼容/推理服务 API） | 本地队列暂存、节点在线后批量回填 |
| **纯 CPU / Android** | `CPUExecutionProvider`（仅轻量分类头或跳过重型视觉嵌入） | 不强行在主入口内嵌重型模型与 GPU 运行时 | 外接推理节点 |

## 2. 模块解耦与契约

1. `src/pixall/preference/inference/` 定义统一 `InferenceProvider` 协议（`tag_image` / `embed_image` / `score_thumb` / `health`）。
2. 自动探测顺序可配置：显式指定（`migraphx` / `directml` / `remote` / `cpu`）> `auto`（Linux 探 MIGraphX → Windows 探 DirectML → 配置了 `remote_url` 则走 Remote → CPU）。
3. **重型模型与运行时绝不打包进主 wheel 或主 App**：通过可选依赖组（`[preference]` / `[rocm]` / `[dml]`）与首次按需下载/挂载模型缓存目录管理体积。
4. 偏好训练语义沿用已锁定设计：主路径为每频道标签权重表（`profile_tag_weights`），表征侧只训轻量 ONNX 视觉评分头，**不微调 CLIP 主干**；LLM 文本提炼与小说翻译一律走可配置 OpenAI 兼容 HTTP 端点（本地 llama.cpp / Ollama / ROCm 服务 / 云端 API）。

## 3. 待真机探针核验项

- Linux 本机 ROCm 版本与对应 `onnxruntime-migraphx` wheel 对 `gfx1200` 的实际算子覆盖与吞吐。
- WD14 v3 ONNX 与 OpenCLIP ViT 图像编码器在 MIGraphX EP / DirectML EP 下的首次编译缓存耗时。
- 外接 `worker-gpu` 节点鉴权（Bearer Token）、断线补推与批量推理接口规格。
