#!/usr/bin/env python3
"""校验 engine/openapi.json 与 FastAPI 实时生成的 OpenAPI schema 保持零漂移。"""

from __future__ import annotations

import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPENAPI_PATH = ROOT / "openapi.json"


def main() -> int:
    from pixall.config.loader import load_config
    from pixall.server.app import build_openapi_schema

    if not OPENAPI_PATH.is_file():
        print(f"ERROR: 缺少契约文件 {OPENAPI_PATH}", file=sys.stderr)
        return 1

    expected = json.dumps(build_openapi_schema(load_config()), ensure_ascii=False, indent=2) + "\n"
    actual = OPENAPI_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")

    if actual != expected:
        diff = "".join(
            difflib.unified_diff(
                actual.splitlines(keepends=True),
                expected.splitlines(keepends=True),
                fromfile="engine/openapi.json (committed)",
                tofile="pixall openapi (generated)",
            )
        )
        print("ERROR: engine/openapi.json 与当前 FastAPI 契约不一致，请执行：", file=sys.stderr)
        print("  cd engine && uv run pixall openapi --output openapi.json", file=sys.stderr)
        print(diff[:4000], file=sys.stderr)
        return 1

    print("OpenAPI schema sync check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
