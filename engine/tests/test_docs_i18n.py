"""验证双语文档对等性与本机绝对路径防泄漏门禁。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("check_docs_i18n", ROOT / "scripts" / "check_docs_i18n.py")
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def test_repo_docs_parity_and_hygiene():
    assert _MOD.check_repo_docs(ROOT) == []


def test_detects_missing_translation_and_leaked_path(tmp_path: Path):
    (tmp_path / "docs" / "zh").mkdir(parents=True)
    (tmp_path / "docs" / "en").mkdir(parents=True)
    (tmp_path / "docs" / "zh" / "index.md").write_text("# 首页\nC:/Users/alice/secret\n", encoding="utf-8")
    errors = _MOD.check_repo_docs(tmp_path)
    assert any("missing English counterpart" in e for e in errors)
    assert any("leaked local absolute path" in e for e in errors)
