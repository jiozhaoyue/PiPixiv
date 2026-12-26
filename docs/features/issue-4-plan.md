# Feature #4: [Feature][P1] 以图反搜级联入口（SauceNAO / Ascii2D / IQDB）

- 优先级：`P1`
- 归属层级：`both`
- 生态对标：`Notsfsssf/pixez-flutter`

## 验收标准

引擎暴露反搜端点并调用 PicImageSearch 级联，前端作品详情与搜索页一键触发

## 自动扫描受影响模块

- `common/data`
- `common/datasource-remote`
- `common/repository`
- `feature/setting`
- `feature/artwork`
- `feature/main`
- `lib_strings`
- `engine/src/pixall`
- `engine/tests`
- `engine/openapi.json`

## 实现步骤

1. 数据契约与状态模型落地（保持与 `engine/openapi.json` 及历史 `UserPreference` 快照兼容）
2. 接口与仓库层实现（补充 `MockEngine` / `pytest` 回归用例）
3. 界面交互与中英双语文案同步（通过 `scripts/check_localizations.py`）

## 自动化验收命令

- `python3 -B scripts/check_localizations.py`
- `./gradlew :common:data:jvmTest :common:repository:jvmTest --tests "com.mrl.pixiv.common.repository.EngineRepositoryTest" --no-daemon`
- `cd engine && uv run --no-sync ruff check src tests scripts`
- `cd engine && uv run --no-sync python scripts/check_docs_i18n.py`
- `cd engine && uv run --no-sync pytest tests -q`
