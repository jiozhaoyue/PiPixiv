#!/usr/bin/env python3
"""零外部付费额度依赖的自动 Feature PR 生成代理。

说明：GitHub Models (`models.github.ai`) 已于 2026-07-30 正式下线（返回 200 text/plain OK）。
因此默认采用零网络消耗的确定性特性方案脚手架；若仓库显式配置了可选免费 OpenAI 兼容接口
(`OPENAI_COMPAT_API_KEY` + `OPENAI_COMPAT_BASE_URL` + `OPENAI_COMPAT_MODEL`)，则优先调用模型生成。
"""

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

DEFAULT_COMPAT_BASE_URL = ""
DEFAULT_COMPAT_MODELS = [
    "gpt-4.1-mini",
    "gpt-4o-mini",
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


def call_openai_compat(
    endpoint: str,
    api_key: str,
    messages: list[dict[str, str]],
    models: list[str],
    timeout: int = 60,
) -> tuple[str, str]:
    errors: list[str] = []
    url = endpoint.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"

    for model in models:
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 4096,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "PiPixiv-Free-PR-Agent/2.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace").strip()
                if not raw_text:
                    errors.append(f"{model}: empty body (HTTP {resp.status})")
                    continue
                if not raw_text.startswith("{"):
                    preview = raw_text[:40].replace("\n", " ")
                    errors.append(f"{model}: non-JSON body (HTTP {resp.status}): {preview!r}")
                    continue
                data = json.loads(raw_text)
                content = data["choices"][0]["message"]["content"]
                return model, content
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            json.JSONDecodeError,
            KeyError,
            IndexError,
            TimeoutError,
            ValueError,
        ) as exc:
            errors.append(f"{model}: {exc}")
            continue
    raise RuntimeError("; ".join(errors))


def build_deterministic_scaffold(
    issue_number: str,
    issue_title: str,
    issue_body: str,
    reason: str | None = None,
) -> dict[str, Any]:
    path = f"docs/features/issue-{issue_number}-plan.md"
    note = (
        f"> 本草稿由 GitHub Actions 自动建分支并生成确定性特性方案（模型回退原因：`{reason}`）。\n\n"
        if reason
        else "> 本草稿由 GitHub Actions 零成本确定性方案生成器自动创建。\n\n"
    )
    content = (
        f"# Feature #{issue_number}: {issue_title}\n\n"
        f"{note}"
        f"## 原始需求与生态对标\n\n"
        f"{issue_body.strip()}\n\n"
        f"## 实现拆解\n\n"
        f"1. 数据模型与契约定义（`:common:data` / `engine/src/pixall/`）\n"
        f"2. 接口与仓库层实现（`:common:datasource-remote` / `:common:repository`）\n"
        f"3. 界面交互与多语言文案（`:feature/*` + `:lib_strings`，通过 `scripts/check_localizations.py`）\n"
        f"4. 自动化单测与回归验证（`KMP Fast Checks` + `Engine CI`）\n"
    )
    return {
        "summary": f"自动创建 Issue #{issue_number} 的特性实现方案与 Draft PR 脚手架（零外部付费额度）。",
        "files": [{"path": path, "content": content}],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="为 Feature Issue 生成 Draft PR 变更（可选接入 OpenAI 兼容免费推理）")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--issue-number", required=True)
    parser.add_argument("--issue-title", required=True)
    parser.add_argument("--issue-body", required=True)
    parser.add_argument("--summary-out", type=Path, default=None)
    parser.add_argument("--written-out", type=Path, default=None)
    args = parser.parse_args(argv)

    compat_key = os.environ.get("OPENAI_COMPAT_API_KEY", "").strip()
    compat_base = os.environ.get("OPENAI_COMPAT_BASE_URL", DEFAULT_COMPAT_BASE_URL).strip()
    compat_models_raw = os.environ.get("OPENAI_COMPAT_MODEL", "").strip()
    models = [m.strip() for m in compat_models_raw.split(",") if m.strip()] or DEFAULT_COMPAT_MODELS

    system_prompt = (
        "你是 PiPixiv（Kotlin Multiplatform + Python engine/）仓库的自动化特性实现代理。"
        "你必须严格输出单个 JSON 对象（禁止额外解释），格式为："
        '{"summary": "中文简要实现说明", "files": [{"path": "相对仓库路径", "content": "完整文件内容"}]}。'
        "要求：最小可运行增量实现，优先新增独立文档/契约/单测，禁止破坏已有文件或引入占位密钥。"
    )
    user_prompt = (
        f"请针对 Issue #{args.issue_number} 生成首个可验证的最小增量实现 PR：\n"
        f"标题：{args.issue_title}\n"
        f"正文：\n{args.issue_body}\n"
        "规则：严禁修改 .github/workflows/、gradle 签名或无关文件。"
    )

    if compat_key and compat_base:
        try:
            model_used, raw = call_openai_compat(
                endpoint=compat_base,
                api_key=compat_key,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                models=models,
            )
            parsed = extract_json_object(raw)
            if not parsed.get("files"):
                raise ValueError("Model returned empty files list")
        except Exception as exc:  # noqa: BLE001
            model_used = "github-actions-deterministic-scaffold"
            parsed = build_deterministic_scaffold(
                args.issue_number, args.issue_title, args.issue_body, reason=str(exc)
            )
    else:
        model_used = "github-actions-deterministic-scaffold"
        parsed = build_deterministic_scaffold(args.issue_number, args.issue_title, args.issue_body)

    written = safe_write_files(args.repo_root, parsed.get("files") or [])
    summary = str(parsed.get("summary") or f"由 {model_used} 自动生成").strip()

    if args.written_out:
        args.written_out.write_text("\n".join(written) + ("\n" if written else ""), encoding="utf-8")

    if args.summary_out:
        args.summary_out.write_text(
            f"引擎：`{model_used}`\n\n{summary}\n\n变更文件：\n" + "\n".join(f"- `{p}`" for p in written) + "\n",
            encoding="utf-8",
        )
    print(f"MODEL={model_used} WRITTEN={len(written)}")
    for p in written:
        print(f"  + {p}")
    return 0 if written else 2


if __name__ == "__main__":
    raise SystemExit(main())
