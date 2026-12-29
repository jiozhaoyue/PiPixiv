# 系统架构规范（Architecture）

## 1. 总体拓扑：单仓全形态 + 三薄壳

同一仓库通过配置切换运行角色，无「只能本地」或「只能云端」限制：

| 部署角色 | 组件组合 | 典型场景 |
|---|---|---|
| `standalone` | 核心 + SQLite + WebUI/Compose | 个人桌面 / 离线 Android |
| `server` | 核心 + Docker + PG/MySQL + WebUI + 鉴权 | NAS / 云服务器 7×24 全功能 |
| `monitor` | 轻量 `pixall monitor`（无大库） | VPS 巡检账号状态与关注变更 |
| `worker-gpu` | `[preference]`（Linux MIGraphX / Windows DirectML / 外接推理服务） | AMD GPU 推理与模型导出，支持远程 HTTP 接入 |

```text
CLI (typer)     ──┐
HTTP+WS (FastAPI)─┼──▶  src/pixall/ (唯一核心业务层)  ──▶  Platform Registry ──▶ adapters/<platform>/
monitor (巡检)   ──┘          │
                              ├── storage/ (SQLAlchemy: SQLite/PG/MySQL + sidecar JSON)
                              ├── accounts/ (账号池 + 健康分 + 串行刷新 + AEAD/keyring 保险库)
                              ├── download/ (真并发 worker + 校验 + 熔断 + 快照 + 调度)
                              ├── rules/ (机械黑白名单 + 作用域 + 回溯 + 多格式 IO)
                              ├── postproc/ (异步队列: ugoira/novel/epub/xmp/avatar)
                              └── preference/ (可选 [preference]: 多频道/WD14/ONNX/SM-2/LLM/反搜)
```

## 2. 仓库标准布局

```text
PiPixiv/                     # 单仓根目录（origin: jiozhaoyue/PiPixiv，upstream: darriousliu/PiPixiv）
├── app/ composeApp/ desktopApp/ iosApp/ web/ common/ feature/ ...   # 上游客户端基座（原样保留）
├── LICENSE                  # 上游 Apache-2.0
├── .github/workflows/
│   ├── develop.yml ...      # 上游 CI（原样保留）
│   └── engine-ci.yml        # PixAll 引擎 CI（监听 engine/**）
└── engine/                  # PixAll 无头 Python 引擎（自包含零冲突子目录）
    ├── pyproject.toml       # src-layout 打包、可选依赖与 ruff/pytest 配置
    ├── uv.lock              # 锁定依赖
    ├── alembic.ini          # Alembic 迁移入口
    ├── pixall.example.toml  # 零本机路径配置模板（pixall.toml 被忽略）
    ├── LICENSE              # GPL-3.0-or-later
    ├── README.md            # 单入口中英双语总览
    ├── .trellis/            # 持久规范、研究主题与会话日志
    ├── src/pixall/          # 唯一 Python 核心包
    ├── docs/zh/ & docs/en/  # 1:1 对等双语用户文档
    ├── scripts/             # 自动化门禁脚本（如 check_docs_i18n.py）
    ├── tests/               # 单元测试与集成测试
    └── research/            # 生态调研资料与工具链
```

## 3. 核心架构不变量

1. **薄壳原则**：CLI、HTTP/WS、`monitor` 严禁包含业务逻辑或直接 `import` 具体平台适配器；一切调用经核心服务与平台注册表动态分派。
2. **六边形边界**：只有 `src/pixall/adapters/<platform>/` 可触碰平台 SDK、Cookie 与上游 HTTP；核心层仅消费标准化 DTO（`PostDTO` / `SourceSpec`）。
3. **双轨 API**：浏览态透传官方字段（`/upstream/pixiv/*`、`/pximg/*`），引擎态使用强契约版本化 `/api/v1/*`。
4. **双层隔离**：机械规则（下载前否决）与偏好评分（多频道独立账本）永不混用或互相抵消。
5. **同构反造轮子红线**：所有端收敛至单一现成高星开源客户端基座二开，并以独立 fork 仓存放（`<repo_root>/<owner>-fork/<name>`，`upstream` 只读拉取，暂不脱离上游关系），符合原生风格、统一写法与规范，严禁自写异构前端“一处维护一个”。
6. **AMD 优先与外接推理**：推理层统一经 `InferenceProvider`（Linux MIGraphX EP / Windows DirectML EP / 外接 HTTP GPU 节点 / CPU 兜底），严禁假设 CUDA 或把重型推理包内嵌主 App。
7. **跨平台红线**：核心代码禁用桌面专属路径与系统调用，Android 双模内嵌方案由实现者通过真机探针选型验证。
