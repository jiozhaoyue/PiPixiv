"""EPUB 3 写出器（FR-N3）：复用成熟开源库 `ebooklib`，支持封面 manifest/spine、动态语言与系列元数据。"""

from __future__ import annotations

import mimetypes
import os
import uuid
from html import escape
from pathlib import Path

try:
    from ebooklib import epub
except ImportError as _exc:  # pragma: no cover - 缺可选依赖分支
    epub = None  # type: ignore[assignment]
    _IMPORT_ERR = _exc
else:
    _IMPORT_ERR = None


def _chapter_html(title: str, text: str, language: str) -> str:
    paras = "\n".join(f"<p>{escape(line.strip())}</p>" for line in text.splitlines() if line.strip())
    return (
        f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="{escape(language)}">'
        f"<head><title>{escape(title)}</title></head>"
        f"<body><h2>{escape(title)}</h2>\n{paras}\n</body></html>"
    )


def write_epub(
    path: str,
    *,
    title: str,
    creator: str,
    chapters: list[dict[str, str]],
    cover_path: str | None = None,
    language: str = "zh",
    series: str | None = None,
    identifier: str | None = None,
) -> None:
    """使用 ebooklib 写出合规 EPUB 3。chapters: [{"title": ..., "text": ...}]。"""
    if epub is None:
        raise ImportError(
            "ebooklib is required for EPUB export; install with `pixall[epub]`"
        ) from _IMPORT_ERR

    lang = (language or "zh").strip()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    book = epub.EpubBook()
    book.set_identifier(identifier or f"urn:uuid:{uuid.uuid4()}")
    book.set_title(title)
    book.set_language(lang)
    if creator:
        book.add_author(creator)
    if series:
        book.add_metadata(None, "meta", series, {"property": "belongs-to-collection", "id": "series"})

    spine: list[object] = []
    if cover_path and os.path.isfile(cover_path):
        cover_file = Path(cover_path)
        ext = cover_file.suffix.lower() or ".jpg"
        cover_name = f"cover{ext}"
        cover_bytes = cover_file.read_bytes()
        # create_page=True 自动注册封面图与 cover.xhtml 到 OPF manifest
        book.set_cover(cover_name, cover_bytes, create_page=True)
        cover_item = book.get_item_with_id("cover")
        if cover_item is not None:
            spine.append(cover_item)
        # 确保封面 MIME 正确（ebooklib 内部通常自动推断，这里仅兜底）
        guessed, _ = mimetypes.guess_type(cover_name)
        cover_img = book.get_item_with_id("cover-img")
        if cover_img is not None and guessed:
            cover_img.media_type = guessed

    spine.append("nav")
    toc_links = []
    for i, ch in enumerate(chapters, start=1):
        fname = f"ch{i:04d}.xhtml"
        ch_title = ch["title"]
        item = epub.EpubHtml(title=ch_title, file_name=fname, lang=lang)
        item.content = _chapter_html(ch_title, ch["text"], lang)
        book.add_item(item)
        spine.append(item)
        toc_links.append(epub.Link(fname, ch_title, f"ch{i}"))

    book.toc = tuple(toc_links)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = spine
    epub.write_epub(path, book)
