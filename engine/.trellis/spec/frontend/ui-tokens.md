# 视觉令牌与设计基准（唯一深色主题）

> **强制基线**：仅保留深色主题（已彻底移除 `#FAFAFA` / `#FFFFFF` 浅色方案、切换开关与 `data-theme` 分支）。

## 1. 核心色板与圆角（沿用团队令牌深色适配）

| 令牌 | 值 | 用途 |
|---|---|---|
| Iris/100 · 80 · 60 | `#5D5FEF` · `#7879F1` · `#A5A6F6` | 主品牌色、激活态、主按钮 |
| Fuschia/100 · 80 · 60 | `#EF5DA8` · `#F178B6` · `#FCDDEC` | 次强调、收藏交互 |
| Accent Blue | `#007BE5` · `#208BE8` · `#18A0FB` | 链接与状态指示 |
| 卡片 / 小控件圆角 | `3px` | `--radius` |
| 主按钮圆角 | `1000px` | `--pill` |
| 字体族 | Work Sans，缺失回退系统无衬线字体 | `--font` |

Figma/MCP 的私密 `fileKey` 与 token 一律不得入库。

## 2. 界面布局基准（复用成熟开源客户端交互）

- `darriousliu/PiPixiv`（~360+★，**已锁定唯一上游 fork 基座**）：Material 3 Expressive、深色动态取色（MaterialKolor）、Compose Multiplatform 全平台架构、下载队列、小说阅读与 AI 翻译。
- `Pixeval/Pixeval`（~3.2k★，交互参考）：桌面端信息密度、批量下载与右键屏蔽语义。
- `Notsfsssf/pixez-flutter`（~13.8k★，交互参考）：免代理浏览、Ugoira 播放与移动端范式。
- `CeuiLiSA/Pixiv-Shaft`（~8.3k★，交互参考）：Android 直连、aria2 集成交互。
- `DowneyRem/PixivSource`（~1.1k★，交互参考）：小说阅读器体验。
- `xuejianxianzun/PixivBatchDownloader`（~5.8k★，交互参考）：过滤条件与定时任务交互语义。
- `pixiv/charcoal`（378★，参考）：官方 design tokens 补充参考。
