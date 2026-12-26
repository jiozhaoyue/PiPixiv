#!/usr/bin/env python3
"""校验 docs/zh/ 与 docs/en/ 一比一对等、无空文件、无泄漏本机个人绝对路径。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZH_DIR = ROOT / "docs" / "zh"
EN_DIR = ROOT / "docs" / "en"
SPEC_DIR = ROOT / ".trellis" / "spec"

LEAK_PATTERNS = (
    re.compile(r"[A-Za-z]:\\\\Users\\\\", re.IGNORECASE),
    re.compile(r"[A-Za-z]:/Users/", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\(?:Repo|Business|Pixiv)\\", re.IGNORECASE),
    re.compile(r"/home/[a-zA-Z0-9._-]+/"),
)


def _md_files(base: Path) -> set[str]:
    if not base.is_dir():
        return set()
    return {p.relative_to(base).as_posix() for p in base.rglob("*.md") if p.is_file()}


def check_repo_docs(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    zh_dir = root / "docs" / "zh"
    en_dir = root / "docs" / "en"
    zh = _md_files(zh_dir)
    en = _md_files(en_dir)
    if not zh:
        errors.append("docs/zh/ is missing or contains no markdown files")
    if not en:
        errors.append("docs/en/ is missing or contains no markdown files")
    for missing in sorted(zh - en):
        errors.append(f"missing English counterpart: docs/en/{missing}")
    for missing in sorted(en - zh):
        errors.append(f"missing Chinese counterpart: docs/zh/{missing}")

    scan_targets = list((zh_dir).rglob("*.md")) + list((en_dir).rglob("*.md"))
    readme = root / "README.md"
    if readme.is_file():
        scan_targets.append(readme)
    spec_dir = root / ".trellis" / "spec"
    if spec_dir.is_dir():
        scan_targets.extend(spec_dir.rglob("*.md"))

    for path in sorted(scan_targets):
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"empty markdown file: {path.relative_to(root).as_posix()}")
        for pattern in LEAK_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(
                    f"leaked local absolute path in {path.relative_to(root).as_posix()}: {match.group(0)}"
                )
    return errors


def main() -> int:
    errors = check_repo_docs()
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("docs i18n parity and hygiene check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
