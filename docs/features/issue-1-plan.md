# Feature #1: [Feature][P0] 桌面端多标签页浏览与快捷切页

> 本草稿由 GitHub Actions 零成本确定性方案生成器自动创建。

## 原始需求与生态对标

<!-- radar-fingerprint: af6c6500c5a1eb93 -->
## 生态对标来源
- 参考仓库：`Pixeval/Pixeval`
- 归属层级：`frontend`
- 优先级：`P0`

## 验收标准
桌面端支持打开多个作品/画师/搜索标签页并支持中键打开与快捷键切换

## 自动化说明
本 Issue 由 `scripts/ecosystem_radar.py` 基于全 Pixiv 生态功能矩阵自动生成；打上 `agent-ready` 标签后可由 `.github/workflows/auto-feature-pr.yml` 自动拉起分支与编码 Agent 提 PR。

## 实现拆解

1. 数据模型与契约定义（`:common:data` / `engine/src/pixall/`）
2. 接口与仓库层实现（`:common:datasource-remote` / `:common:repository`）
3. 界面交互与多语言文案（`:feature/*` + `:lib_strings`，通过 `scripts/check_localizations.py`）
4. 自动化单测与回归验证（`KMP Fast Checks` + `Engine CI`）
