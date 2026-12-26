#!/usr/bin/env python3
"""基于 GitHub Actions 内置 GITHUB_TOKEN + 免费 GitHub Models 的自动 Feature PR 代码生成代理。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MODELS_ENDPOINT = "https://models.github.ai/inference/chat/completions"
DEFAULT_MODELS = [
    "openai/gpt-4.1-mini",
    "openai/gpt-4o-mini",
    "meta/llama-3.3-70b-instruct",
]


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Model output root must be a JSON object")
    return data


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


def call_github_models(
    token: str,
    messages: list[dict[str, str]],
    models: list[str] | None = None,
    timeout: int = 60,
) -> tuple[str, str]:
    last_err: Exception | None = None
    for model in models or DEFAULT_MODELS:
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 4096,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            MODELS_ENDPOINT,
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github+json",
                "User-Agent": "PiPixiv-Free-PR-Agent/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                return model, content
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, TimeoutError) as exc:
            last_err = exc
            continue
    raise RuntimeError(f"All GitHub Models candidates failed: {last_err}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="使用免费 GitHub Models 为 Feature Issue 生成 PR 变更")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--issue-number", required=True)
    parser.add_argument("--issue-title", required=True)
    parser.add_argument("--issue-body", required=True)
    parser.add_argument("--summary-out", type=Path, default=None)
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("Missing GITHUB_TOKEN", file=sys.stderr)
        return 1

    system_prompt = (
        "你是 PiPixiv（Kotlin Multiplatform + Python engine/）仓库的自动化特性实现代理。"
        "你必须严格输出单个 JSON 对象（禁止额外解释），格式为："
        '{"summary": "中文简要实现说明", "files": [{"path": "相对仓库路径", "content": "完整文件内容"}]}。'
        "要求：最小可运行增量实现，优先新增独立文档/契约/单测，禁止破坏已有文件或引入占位密钥。"
        "若涉及客户端新功能，优先在 docs/features/ 落盘精确设计与验收清单，避免破坏未验证的 Gradle 编译。"
    )
    user_prompt = (
        f"请针对 Issue #{args.issue_number} 生成首个可验证的最小增量实现 PR：\n"
        f"标题：{args.issue_title}\n"
        f"正文：\n{args.issue_body}\n"
        f"规则：严禁修改 .github/workflows/、gradle 签名或无关文件。"
    )

    model_used, raw = call_github_models(
        token=token,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    parsed = extract_json_object(raw)
    files = parsed.get("files") or []
    written = safe_write_files(args.repo_root, files)
    summary = str(parsed.get("summary") or f"由免费 GitHub Models ({model_used}) 自动生成").strip()

    if args.summary_out:
        args.summary_out.write_text(
            f"模型：`{model_used}`\n\n{summary}\n\n变更文件：\n" + "\n".join(f"- `{p}`" for p in written) + "\n",
            encoding="utf-8",
        )
    print(f"MODEL={model_used} WRITTEN={len(written)}")
    for p in written:
        print(f"  + {p}")
    return 0 if written else 2


if __name__ == "__main__":
    raise SystemExit(main())
