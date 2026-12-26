# Feature #5: [Feature][P1] 动图 Ugoira 精确帧延迟导出 GIF / WebP / MP4

- 优先级：`P1`
- 归属层级：`both`
- 生态对标：`Notsfsssf/pixez-flutter`

## 验收标准

引擎按帧延迟精确转码输出并在客户端提供格式选择与导出进度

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
