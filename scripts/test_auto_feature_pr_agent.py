import tempfile
import unittest
from pathlib import Path

import auto_feature_pr_agent as agent


SAMPLE_BODY = """<!-- radar-fingerprint: af6c6500c5a1eb93 -->
## 生态对标来源
- 参考仓库：`Pixeval/Pixeval`
- 归属层级：`both`
- 优先级：`P0`

## 验收标准
支持一键屏蔽并双向同步引擎规则
"""


class AutoFeaturePrAgentTest(unittest.TestCase):
    def test_parse_metadata_extracts_all_fields(self):
        meta = agent.parse_issue_metadata(SAMPLE_BODY)
        self.assertEqual(meta["reference"], "Pixeval/Pixeval")
        self.assertEqual(meta["layer"], "both")
        self.assertEqual(meta["priority"], "P0")
        self.assertEqual(meta["fingerprint"], "af6c6500c5a1eb93")
        self.assertIn("一键屏蔽", meta["acceptance"])

    def test_safe_write_blocks_traversal_and_writes_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            written = agent.safe_write_files(root, [{"path": "docs/features/test.md", "content": "hello\n"}])
            self.assertEqual(written, ["docs/features/test.md"])
            with self.assertRaises(ValueError):
                agent.safe_write_files(root, [{"path": "../escape.txt", "content": "bad"}])
            with self.assertRaises(ValueError):
                agent.safe_write_files(root, [{"path": ".git/config", "content": "bad"}])

    def test_cli_generates_repo_grounded_plan_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "common/data").mkdir(parents=True)
            (root / "engine/src/pixall").mkdir(parents=True)
            summary_out = root / "summary.md"
            written_out = root / "written.txt"

            rc = agent.main(
                [
                    "--repo-root",
                    str(root),
                    "--issue-number",
                    "7",
                    "--issue-title",
                    "[Feature][P0] 测试特性",
                    "--issue-body",
                    SAMPLE_BODY,
                    "--summary-out",
                    str(summary_out),
                    "--written-out",
                    str(written_out),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(written_out.read_text(encoding="utf-8").strip(), "docs/features/issue-7-plan.md")
            plan_text = (root / "docs/features/issue-7-plan.md").read_text(encoding="utf-8")
            self.assertIn("`common/data`", plan_text)
            self.assertIn("`engine/src/pixall`", plan_text)
            self.assertIn("pytest tests -q", plan_text)


if __name__ == "__main__":
    unittest.main()
