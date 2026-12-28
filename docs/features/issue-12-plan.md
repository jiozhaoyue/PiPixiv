# Feature #12: [Feature][P1] 画师改名按 creator_id 自动合目录与 XMP 元数据写回

- 优先级：`P1`
- 归属层级：`engine`
- 生态对标：`Nandaka/PixivUtil2`

## 验收标准

抓取时检测画师改名自动合并目录并可选写回标签/画师/来源 XMP 元数据

## 自动扫描受影响模块

- `engine/src/pixall`
- `engine/tests`
- `engine/openapi.json`

## 实现步骤

1. 数据契约与状态模型落地（保持与 `engine/openapi.json` 及历史 `UserPreference` 快照兼容）
2. 接口与仓库层实现（补充 `MockEngine` / `pytest` 回归用例）
3. 界面交互与中英双语文案同步（通过 `scripts/check_localizations.py`）

## 自动化验收命令

- `cd engine && uv run --no-sync ruff check src tests scripts`
- `cd engine && uv run --no-sync python scripts/check_docs_i18n.py`
- `cd engine && uv run --no-sync pytest tests -q`
