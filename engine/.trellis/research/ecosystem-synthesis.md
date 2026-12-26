# 生态历史调研沉淀（Synthesis）

> 本文件汇总保留自全仓历史研究的可复用结论；原始数据保留在仓库根目录 `research/`（2,420 仓登记册 `registry.json` / `registry.md`、47 份深度档案 `deep/`、`ANALYSIS.md`、可复用工具链 `tools/`、`keywords.tsv`、`targets.txt`、`raw/*.json`）。

## 1. 引擎核心标杆分工（拒绝造轮子，直接吸收优点/复用依赖）

| 开源项目 | 星数 / 许可 | 吸收 / 复用方式 |
|---|---|---|
| `mikf/gallery-dl` | 20.5k★ / GPL-2.0 | Extractor 插件分层、配置/命名、归档去重、cookie-from-browser、ugoira 精确转换、Pixiv+FANBOX 双支持（现已迁 Codeberg） |
| `Nandaka/PixivUtil2` | 2.7k★ / BSD-2 | 来源矩阵天花板（含 FANBOX/Sketch/书签/标题说明搜索）、XMP 元数据写回、`sidecar` 理念 |
| `xuejianxianzun/PixivBatchDownloader` | 5.8k★ / GPL-3.0 | 多维过滤条件、定时爬取、断点续传、小说 TXT/EPUB、头像封面语义 |
| `eggplants/get-pixivpy-token` (`gppt`) | ~199★ | PKCE/2FA（TOTP/1Password）重授权与 profile 多账号 token 管理（替代手写授权流程） |
| `txperl/PixivBiu` | 1.5k★ / MIT | Core Server + Shell 客户端分离与 Docker/env 配置思路 |
| `y-young/nazurin` | 329★ / MIT | site × storage × database 三层可插拔架构 |
| `Ljzd-PRO/KToolBox` | 597★ / BSD-3 | CLI+库双形态参考（Kemono 镜像不进主线） |
| `kitUIN/PicImageSearch` | 738★ / MIT | `[preference]` 以图反搜级联现成 Python 依赖（聚合 SauceNAO/IQDB/Ascii2D/trace.moe） |
| `kanasimi/work_crawler` | 4.4k★ | 小说系列合并与 EPUB 输出语义（Python 实现优先复用 `ebooklib`） |
| `Mapaler/PixivUserBatchDownload` | 1.2k★ | 可选 `aria2` RPC 外挂通道交互 |
| `mashirozx/Pixiv-Nginx` / `URenko/Accesser` | 2k★ / 1.1k★ | SNI 阻断与反代通道思路 |

## 2. 历史未决调研课题闭环状态（来自原 Wayfinder 票据）

1. **多账号轮换与限流缺口（原票 06）**：`gallery-dl` / `pixivpy` 提供单号抓取与基础间隔，但**缺失 10+ 账号池健康分账本、全局串行刷新（防轮换覆盖）、私有目标强绑定账号路由与熔断雪崩防护**——这正是自研核心 `src/pixall/accounts/` 与 `download/` 的存在理由。
2. **以图反搜限额与级联（原票 07）**：直接使用 `PicImageSearch` 成熟库做级联调用（本地缓存/哈希 → SauceNAO → Ascii2D/IQDB），配合配额冷却账本；绝不手写各反搜站 HTML 解析器。
3. **AMD 推理可行路径（原票 08）**：已单独沉淀至 [amd-rocm-inference.md](amd-rocm-inference.md)（Linux 走 MIGraphX EP，Windows 走 DirectML EP，外接 GPU 节点走 HTTP 协议）。
4. **Immich 集成（原票 09）**：已正式废除，全部浏览与评分入口收敛至唯一同构客户端基座。

## 3. 从历史工程踩坑提炼的永久纪律（零代码兼容，仅留工程思想）

1. **大陆双重网络阻断**：DNS 污染 + TLS SNI 阻断，必须代理/合规反代；刷新 token 必须用主凭证对且携带 `get_secure_url=1`。
2. **401 并发竞态**：多 worker 同时 401 触发刷新会导致轮换覆盖；必须全局串行锁 + `token_generation` 双检 + 原子写回。
3. **状态正交分离**：`cloud_status`（404 删除保绝版）vs `file_status`（重试超限进 `dead`）vs 机械过滤（入队前否决不入状态机）vs 软删墓碑（频道强负样本锁，防自动补回）。
4. **反饥饿与坏图防御**：FIFO/RR/SJF 三调度 + `Content-Length` 强校验 + 熔断防雪崩 + 画师改名按 `creator_id` 合并目录 + 物理快照（仅页数/URL 变才保留旧版再重下）。
5. **Crawler 边界（原 `07-28-02` 设计稿）**：只有 `adapters/<platform>/` 允许碰平台 SDK/HTTP；核心层只认标准化 `SourceSpec` / `PostDTO`。
6. **反模式清零**：永久杜绝 Streamlit 业务面板、NocoDB 裸表 CRUD、Gradio 原型、异构手写多套前端、单 token 配置与空壳占位假完成。

## 4. `research/` 原始资料维护建议

- `research/tools/`（`scan.py`/`fetch.py`/`merge.py`/`pixall_config.py`）保持零硬编码可重复运行；本地配置 `research/config.json` 仍保持 gitignored。
- 后续增补平台/依赖调研时，优先把结论写入 `.trellis/research/<topic>.md` 并更新本索引。
