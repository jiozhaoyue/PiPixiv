"""小说 TXT 写出（FR-N3）。"""

from __future__ import annotations

import os


def write_novel_txt(path: str, *, title: str, creator: str, chapters: list[dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{title}\n作者: {creator}\n{'=' * 40}\n\n")
        for ch in chapters:
            f.write(f"◆ {ch['title']}\n\n")
            f.write(ch["text"].strip() + "\n\n")
