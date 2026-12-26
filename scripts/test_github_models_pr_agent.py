import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import github_models_pr_agent as agent


class _FakeResponse:
    def __init__(self, body: str, status: int = 200):
        self._body = body.encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class GithubModelsPrAgentTest(unittest.TestCase):
    def test_extract_json_from_fenced_block(self):
        raw = "说明文字\n```json\n{\"summary\": \"ok\", \"files\": [{\"path\": \"docs/a.md\", \"content\": \"hi\"}]}\n```"
        data = agent.extract_json_object(raw)
        self.assertEqual(data["summary"], "ok")
        self.assertEqual(data["files"][0]["path"], "docs/a.md")

    def test_safe_write_blocks_traversal_and_writes_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            written = agent.safe_write_files(root, [{"path": "docs/features/test.md", "content": "hello\n"}])
            self.assertEqual(written, ["docs/features/test.md"])
            self.assertEqual((root / "docs/features/test.md").read_text(encoding="utf-8"), "hello\n")

            with self.assertRaises(ValueError):
                agent.safe_write_files(root, [{"path": "../escape.txt", "content": "bad"}])

            with self.assertRaises(ValueError):
                agent.safe_write_files(root, [{"path": ".git/config", "content": "bad"}])

    def test_deterministic_scaffold_without_external_api_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary_out = root / "summary.md"
            written_out = root / "written.txt"
            env = {k: v for k, v in os.environ.items() if not k.startswith("OPENAI_COMPAT_")}
            with mock.patch.dict(os.environ, env, clear=True):
                rc = agent.main(
                    [
                        "--repo-root",
                        str(root),
                        "--issue-number",
                        "42",
                        "--issue-title",
                        "Test Feature",
                        "--issue-body",
                        "Acceptance criteria here",
                        "--summary-out",
                        str(summary_out),
                        "--written-out",
                        str(written_out),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(written_out.read_text(encoding="utf-8").strip(), "docs/features/issue-42-plan.md")
            self.assertIn("github-actions-deterministic-scaffold", summary_out.read_text(encoding="utf-8"))
            self.assertTrue((root / "docs/features/issue-42-plan.md").exists())

    def test_openai_compat_rejects_non_json_ok_stub(self):
        with mock.patch("urllib.request.urlopen", return_value=_FakeResponse("OK", status=200)):
            with self.assertRaises(RuntimeError) as ctx:
                agent.call_openai_compat(
                    endpoint="https://example.invalid/v1",
                    api_key="test-key",
                    messages=[{"role": "user", "content": "hi"}],
                    models=["gpt-4.1-mini"],
                )
        self.assertIn("non-JSON body", str(ctx.exception))

    def test_openai_compat_succeeds_with_valid_json(self):
        payload = "{\"choices\":[{\"message\":{\"content\":\"{\\\"summary\\\":\\\"done\\\",\\\"files\\\":[{\\\"path\\\":\\\"docs/x.md\\\",\\\"content\\\":\\\"x\\\"}]}\"}}]}"
        with mock.patch("urllib.request.urlopen", return_value=_FakeResponse(payload, status=200)):
            model, content = agent.call_openai_compat(
                endpoint="https://example.invalid/v1",
                api_key="test-key",
                messages=[{"role": "user", "content": "hi"}],
                models=["gpt-4.1-mini"],
            )
        self.assertEqual(model, "gpt-4.1-mini")
        self.assertEqual(agent.extract_json_object(content)["summary"], "done")


if __name__ == "__main__":
    unittest.main()
