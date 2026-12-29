#!/usr/bin/env python3
"""Pixiv 开源生态自动对标与 Feature Issue 生成器。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_WATCHLIST = Path(__file__).with_name("ecosystem-watchlist.json")
DEFAULT_MATRIX = Path(__file__).with_name("feature-parity-matrix.json")


def fingerprint_for(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def github_get_json(url: str, token: str | None = None, timeout: int = 15) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PiPixiv-Ecosystem-Radar/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_repo_snapshot(repo: str, token: str | None = None) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "repo": repo,
        "stars": None,
        "pushed_at": None,
        "latest_release": None,
        "recent_features": [],
        "error": None,
    }
    try:
        meta = github_get_json(f"https://api.github.com/repos/{repo}", token=token)
        snap["stars"] = meta.get("stargazers_count")
        snap["pushed_at"] = meta.get("pushed_at")
    except Exception as exc:  # noqa: BLE001
        snap["error"] = f"meta: {exc}"
        return snap

    try:
        rel = github_get_json(f"https://api.github.com/repos/{repo}/releases/latest", token=token)
        snap["latest_release"] = {
            "tag": rel.get("tag_name"),
            "name": rel.get("name") or rel.get("tag_name"),
            "published_at": rel.get("published_at"),
            "url": rel.get("html_url"),
        }
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            snap["error"] = f"release: {exc}"
    except Exception:  # noqa: BLE001
        pass

    try:
        commits = github_get_json(f"https://api.github.com/repos/{repo}/commits?per_page=8", token=token)
        for item in commits if isinstance(commits, list) else []:
            msg = (item.get("commit", {}).get("message") or "").splitlines()[0].strip()
            low = msg.lower()
            if low.startswith(("feat", "add ", "support ", "implement ")) or "feature" in low:
                snap["recent_features"].append(
                    {
                        "sha": (item.get("sha") or "")[:8],
                        "message": msg,
                        "url": item.get("html_url"),
                    }
                )
    except Exception:  # noqa: BLE001
        pass

    return snap


def build_candidate_issues(
    matrix: dict[str, Any],
    snapshots: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for feat in matrix.get("features", []):
        if feat.get("status") != "missing":
            continue
        if feat.get("priority") not in ("P0", "P1"):
            continue
        fp = fingerprint_for(f"matrix:{feat['id']}")
        sources = ", ".join(f"`{s}`" for s in feat.get("source_apps", []))
        body = (
            f"<!-- radar-fingerprint: {fp} -->\n"
            f"## 生态对标来源\n"
            f"- 参考仓库：{sources}\n"
            f"- 归属层级：`{feat.get('layer')}`\n"
            f"- 优先级：`{feat.get('priority')}`\n\n"
            f"## 验收标准\n"
            f"{feat.get('acceptance')}\n\n"
            f"## 自动化说明\n"
            f"本 Issue 由 `scripts/ecosystem_radar.py` 基于全 Pixiv 生态功能矩阵自动生成，供人工排期与真实 PR 实现引用。\n"
        )
        candidates.append(
            {
                "fingerprint": fp,
                "title": f"[Feature][{feat.get('priority')}] {feat['title']}",
                "body": body,
                "labels": ["ecosystem-radar", "enhancement"],
            }
        )

    tracked_release_repos = {
        "darriousliu/PiPixiv",
        "Pixeval/Pixeval",
        "Notsfsssf/pixez-flutter",
        "txperl/PixivBiu",
        "magic-cucumber/Pixiv-MultiPlatform",
        "redtidev1918/PixivFlow",
        "book000/pixivts",
    }
    for snap in snapshots:
        rel = snap.get("latest_release")
        if not rel or not rel.get("tag"):
            continue
        if snap["repo"] not in tracked_release_repos:
            continue
        fp = fingerprint_for(f"release:{snap['repo']}:{rel['tag']}")
        body = (
            f"<!-- radar-fingerprint: {fp} -->\n"
            f"## 生态上游新版本对标\n"
            f"- 仓库：`{snap['repo']}`（★ {snap.get('stars')}）\n"
            f"- 版本：`{rel['tag']}`（{rel.get('published_at')}）\n"
            f"- 链接：{rel.get('url')}\n\n"
            f"## 建议动作\n"
            f"核对上述版本新增特性与修复，评估同步至本仓前端或 `engine/`。\n"
        )
        candidates.append(
            {
                "fingerprint": fp,
                "title": f"[Radar] 评估同步 {snap['repo']} {rel['tag']} 新特性",
                "body": body,
                "labels": ["ecosystem-radar", "enhancement"],
            }
        )
    return candidates


def list_existing_fingerprints(target_repo: str) -> set[str]:
    cmd = [
        "gh", "issue", "list", "-R", target_repo,
        "--state", "all", "--limit", "200", "--json", "body",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return set()
    existing: set[str] = set()
    for item in json.loads(res.stdout or "[]"):
        body = item.get("body") or ""
        marker = "<!-- radar-fingerprint: "
        idx = body.find(marker)
        if idx != -1:
            end = body.find(" -->", idx)
            if end != -1:
                existing.add(body[idx + len(marker) : end].strip())
    return existing


def ensure_labels(target_repo: str, labels: list[str]) -> None:
    colors = {
        "ecosystem-radar": "1d76db",
        "enhancement": "a2eeef",
        "agent-ready": "0e8a16",
    }
    for label in labels:
        subprocess.run(
            ["gh", "label", "create", label, "-R", target_repo, "--color", colors.get(label, "5319e7"), "--force"],
            capture_output=True, text=True, check=False,
        )


def render_markdown_report(
    matrix: dict[str, Any],
    snapshots: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Pixiv 生态自动对标报告（{now}）",
        "",
        "## 一、生态标杆仓库快照",
        "",
        "| 仓库 | 分类 | Stars | 最新 Release | 近期新特性提交 |",
        "|---|---|---:|---|---|",
    ]
    for snap in snapshots:
        rel = snap.get("latest_release") or {}
        rel_str = rel.get("tag") or "-"
        feats = "; ".join(f"`{c['sha']}` {c['message']}" for c in snap.get("recent_features", [])[:2]) or "-"
        if snap.get("error"):
            feats = f"ERROR: {snap['error']}"
        lines.append(f"| `{snap['repo']}` | {snap.get('category', '-')} | {snap.get('stars') or '-'} | {rel_str} | {feats} |")

    lines.extend([
        "",
        "## 二、跨 App 核心功能对标矩阵",
        "",
        "| 优先级 | 状态 | 层级 | 功能 | 来源参考 |",
        "|---|---|---|---|---|",
    ])
    for feat in matrix.get("features", []):
        sources = ", ".join(feat.get("source_apps", []))
        lines.append(f"| {feat['priority']} | `{feat['status']}` | `{feat['layer']}` | {feat['title']} | {sources} |")

    lines.extend(["", f"## 三、候选自动提单队列（共 {len(candidates)} 条）", ""])
    for c in candidates:
        lines.append(f"- `{c['fingerprint']}` {c['title']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pixiv 生态自动对标与 Feature Issue 生成器")
    parser.add_argument("--watchlist", type=Path, default=DEFAULT_WATCHLIST)
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--target-repo", default=os.environ.get("GITHUB_REPOSITORY", "jiozhaoyue/PiPixiv"))
    parser.add_argument("--report-out", type=Path, default=None)
    parser.add_argument("--create-issues", action="store_true")
    parser.add_argument("--max-issues", type=int, default=5)
    parser.add_argument("--offline", action="store_true", help="跳过联网抓取，仅基于功能矩阵生成报告")
    args = parser.parse_args(argv)

    watchlist = json.loads(args.watchlist.read_text(encoding="utf-8"))
    matrix = json.loads(args.matrix.read_text(encoding="utf-8"))
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    snapshots: list[dict[str, Any]] = []
    for item in watchlist.get("repositories", []):
        if args.offline:
            snap = {"repo": item["repo"], "category": item["category"], "stars": None, "latest_release": None, "recent_features": [], "error": None}
        else:
            snap = fetch_repo_snapshot(item["repo"], token=token)
            snap["category"] = item["category"]
        snapshots.append(snap)

    candidates = build_candidate_issues(matrix, snapshots)
    report = render_markdown_report(matrix, snapshots, candidates)

    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(report, encoding="utf-8")

    created = 0
    if args.create_issues:
        ensure_labels(args.target_repo, ["ecosystem-radar", "enhancement"])
        existing = list_existing_fingerprints(args.target_repo)
        for cand in candidates:
            if created >= args.max_issues:
                break
            if cand["fingerprint"] in existing:
                continue
            cmd = [
                "gh", "issue", "create", "-R", args.target_repo,
                "--title", cand["title"], "--body", cand["body"],
            ]
            for lb in cand["labels"]:
                cmd.extend(["--label", lb])
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode == 0:
                created += 1
                print(f"CREATED ISSUE: {res.stdout.strip()}")
            else:
                print(f"WARN issue create failed: {res.stderr.strip()}", file=sys.stderr)

    print(report)
    if args.create_issues:
        print(f"Total issues created: {created}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
