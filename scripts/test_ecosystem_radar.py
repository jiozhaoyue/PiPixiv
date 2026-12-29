"""ecosystem_radar.py 离线单元测试。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import ecosystem_radar


class EcosystemRadarTest(unittest.TestCase):
    def test_fingerprint_deterministic(self) -> None:
        self.assertEqual(
            ecosystem_radar.fingerprint_for("matrix:desktop-multi-tab"),
            ecosystem_radar.fingerprint_for("matrix:desktop-multi-tab"),
        )
        self.assertNotEqual(
            ecosystem_radar.fingerprint_for("matrix:a"),
            ecosystem_radar.fingerprint_for("matrix:b"),
        )

    def test_build_candidates_filters_status_and_priority(self) -> None:
        matrix = {
            "features": [
                {"id": "f1", "title": "P0 缺失", "source_apps": ["Pixeval/Pixeval"], "layer": "frontend", "priority": "P0", "status": "missing", "acceptance": "ok"},
                {"id": "f2", "title": "已完成", "source_apps": ["Pixeval/Pixeval"], "layer": "frontend", "priority": "P0", "status": "done", "acceptance": "ok"},
                {"id": "f3", "title": "P2 暂不自动建单", "source_apps": ["Pixeval/Pixeval"], "layer": "engine", "priority": "P2", "status": "missing", "acceptance": "ok"},
            ]
        }
        snapshots = [
            {
                "repo": "Pixeval/Pixeval",
                "category": "client-desktop",
                "stars": 3200,
                "latest_release": {"tag": "v4.9.0", "published_at": "2026-12-01", "url": "https://example.com"},
                "recent_features": [],
            }
        ]
        cands = ecosystem_radar.build_candidate_issues(matrix, snapshots)
        self.assertEqual(len(cands), 2)
        self.assertNotIn("agent-ready", cands[0]["labels"])
        self.assertIn("ecosystem-radar", cands[0]["labels"])
        self.assertIn("radar-fingerprint:", cands[0]["body"])
        self.assertIn("Pixeval/Pixeval v4.9.0", cands[1]["title"])

    def test_offline_cli_generates_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.md"
            rc = ecosystem_radar.main(["--offline", "--report-out", str(out)])
            self.assertEqual(rc, 0)
            text = out.read_text(encoding="utf-8")
            self.assertIn("Pixiv 生态自动对标报告", text)
            self.assertIn("Pixeval/Pixeval", text)


if __name__ == "__main__":
    unittest.main()
