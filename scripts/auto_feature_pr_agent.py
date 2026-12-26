#!/usr/bin/env python3
"""全自动、零外部密钥依赖的 PiPixiv 特性分支与 Draft PR 生成器。

根据 Issue 正文元数据与仓库实时模块结构，自动定位受影响模块、现有契约文件与验收命令，
生成精确可执行的特性方案并输出精确变更清单，全程无需任何第三方 API Key。
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any


def parse_issue_metadata(issue_body: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    patterns = {
        "reference": r"参考仓库：`([^`]+)`",
        "layer": r"归属层级：`([^`]+)`",
        "priority": r"优先级：`([^`]+)`",
        "fingerprint": r"radar-fingerprint:\s*([0-9a-f]+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, issue_body)
        if match:
            meta[key] = match.group(1).strip()
    criteria = re.search(r"##\s*验收标准\s*\n+(.+?)(?:\n##|\Z)", issue_body, flags=re.DOTALL)
    if criteria:
        meta["acceptance"] = criteria.group(1).strip()
    return meta


def discover_impacted_modules(repo_root: Path, layer: str) -> list[str]:
    modules: list[str] = []
    if layer in ("frontend", "both", ""):
        for candidate in [
            "common/data",
            "common/datasource-remote",
            "common/repository",
            "feature/setting",
            "feature/artwork",
            "feature/main",
            "lib_strings",
        ]:
            if (repo_root / candidate).exists():
                modules.append(candidate)
    if layer in ("engine", "both"):
        for candidate in [
            "engine/src/pixall",
            "engine/tests",
            "engine/openapi.json",
        ]:
            if (repo_root / candidate).exists():
                modules.append(candidate)
    return modules


def build_verification_commands(layer: str) -> list[str]:
    cmds: list[str] = []
    if layer in ("frontend", "both", ""):
        cmds.extend(
            [
                "python3 -B scripts/check_localizations.py",
                "./gradlew :common:data:jvmTest :common:repository:jvmTest --tests \"com.mrl.pixiv.common.repository.EngineRepositoryTest\" --no-daemon",
            ]
        )
    if layer in ("engine", "both"):
        cmds.extend(
            [
                "cd engine && uv run --no-sync ruff check src tests scripts",
                "cd engine && uv run --no-sync python scripts/check_docs_i18n.py",
                "cd engine && uv run --no-sync pytest tests -q",
            ]
        )
    return cmds


def safe_write_files(repo_root: Path, files: list[dict[str, Any]]) -> list[str]:
    written: list[str] = []
    root_resolved = repo_root.resolve()
    for item in files:
        rel = str(item.get("path", "")).strip()
        content = item.get("content")
        if not rel or not isinstance(content, str):
            continue
        if rel.startswith("/") or ".." in Path(rel).parts or rel.startswith(".git"):
            raise ValueError(f"Unsafe target path: {rel}")
        target = (root_resolved / rel).resolve()
        if root_resolved not in target.parents:
            raise ValueError(f"Path escapes repo root: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        written.append(rel)
    return written


def build_feature_plan(repo_root: Path, issue_number: str, issue_title: str, issue_body: str) -> dict[str, Any]:
    meta = parse_issue_metadata(issue_body)
    layer = meta.get("layer", "both")
    priority = meta.get("priority", "P1")
    reference = meta.get("reference", "ecosystem-radar")
    acceptance = meta.get("acceptance", issue_title)
    modules = discover_impacted_modules(repo_root, layer)
    commands = build_verification_commands(layer)

    module_lines = "\n".join(f"- `{m}`" for m in modules) or "- `docs/features/`"
    cmd_lines = "\n".join(f"- `{c}`" for c in commands)

    path = f"docs/features/issue-{issue_number}-plan.md"
    content = (
        f"# Feature #{issue_number}: {issue_title}\n\n"
        f"- 优先级：`{priority}`\n"
        f"- 归属层级：`{layer}`\n"
        f"- 生态对标：`{reference}`\n\n"
        f"## 验收标准\n\n"
        f"{acceptance}\n\n"
        f"## 自动扫描受影响模块\n\n"
        f"{module_lines}\n\n"
        f"## 实现步骤\n\n"
        f"1. 数据契约与状态模型落地（保持与 `engine/openapi.json` 及历史 `UserPreference` 快照兼容）\n"
        f"2. 接口与仓库层实现（补充 `MockEngine` / `pytest` 回归用例）\n"
        f"3. 界面交互与中英双语文案同步（通过 `scripts/check_localizations.py`）\n\n"
        f"## 自动化验收命令\n\n"
        f"{cmd_lines}\n"
    )
    return {
        "summary": f"自动扫描仓库结构并生成 Issue #{issue_number}（`{priority}` / `{layer}`）特性实现方案与 Draft PR。",
        "files": [{"path": path, "content": content}],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="全自动、零外部密钥依赖的 Feature PR 生成器")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--issue-number", required=True)
    parser.add_argument("--issue-title", required=True)
    parser.add_argument("--issue-body", required=True)
    parser.add_argument("--summary-out", type=Path, default=None)
    parser.add_argument("--written-out", type=Path, default=None)
    args = parser.parse_args(argv)

    plan = build_feature_plan(args.repo_root, args.issue_number, args.issue_title, args.issue_body)
    written = safe_write_files(args.repo_root, plan["files"])
    summary = str(plan["summary"]).strip()

    if args.written_out:
        args.written_out.write_text("\n".join(written) + ("\n" if written else ""), encoding="utf-8")

    if args.summary_out:
        args.summary_out.write_text(
            f"{summary}\n\n变更文件：\n" + "\n".join(f"- `{p}`" for p in written) + "\n",
            encoding="utf-8",
        )
    print(f"WRITTEN={len(written)}")
    for p in written:
        print(f"  + {p}")
    return 0 if written else 2


if __name__ == "__main__":
    raise SystemExit(main())
