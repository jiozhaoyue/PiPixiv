"""github_models_pr_agent.py 离线单元测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import github_models_pr_agent as agent


class GithubModelsPrAgentTest(unittest.TestCase):
    def test_extract_json_from_fenced_block(self) -> None:
        raw = '```json\n{"summary": "ok", "files": [{"path": "docs/a.md", "content": "hi"}]}\n```'
        parsed = agent.extract_json_object(raw)
        self.assertEqual(parsed["summary"], "ok")
        self.assertEqual(len(parsed["files"]), 1)

    def test_safe_write_blocks_traversal_and_writes_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            written = agent.safe_write_files(root, [{"path": "docs/features/x.md", "content": "hello\n"}])
            self.assertEqual(written, ["docs/features/x.md"])
            self.assertEqual((root / "docs/features/x.md").read_text(encoding="utf-8"), "hello\n")
            with self.assertRaises(ValueError):
                agent.safe_write_files(root, [{"path": "../escape.txt", "content": "bad"}])


if __name__ == "__main__":
    unittest.main()
