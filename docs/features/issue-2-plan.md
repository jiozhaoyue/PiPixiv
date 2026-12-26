# Feature #2: [Feature][P0] 作品卡片右键/长按一键屏蔽画师与标签并双向同步引擎规则

- 优先级：`P0`
- 归属层级：`both`
- 生态对标：`Pixeval/Pixeval`

## 验收标准

卡片菜单可直接屏蔽画师或标签，已启用引擎时同步写入 /api/v1/rules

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
