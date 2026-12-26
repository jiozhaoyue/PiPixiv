"""Pixiv 来源矩阵（FR-S1/S2）：SourceSpec → 标准化 PostDTO 迭代。

响应字段映射以 Pixiv App-API 公开行为为准；分页自动翻页（max_pages 保护）。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pixall.adapters.pixiv.api_app import PixivAppAPI
from pixall.core.ports import PostDTO, SourceSpec

MAX_PAGES = 10000  # 单来源翻页保护（配置可覆盖，此处为防御性上限）


def _illust_type(raw_type: str, page_count: int) -> str:
    if raw_type == "ugoira":
        return "ugoira"
    if raw_type == "manga" or page_count > 1:
        return "manga"
    return "illust"


def _original_urls(illust: dict[str, Any]) -> tuple[str, ...]:
    single = illust.get("meta_single_page", {}).get("original_image_url")
    pages = illust.get("meta_pages") or []
    urls = [p.get("images", {}).get("original") for p in pages]
    urls = [u for u in urls if u]
    if not urls and single:
        urls = [single]
    return tuple(urls)


def _thumb_url(illust: dict[str, Any]) -> str | None:
    return illust.get("image_urls", {}).get("square_medium") or illust.get("image_urls", {}).get("medium")


def illust_to_dto(illust: dict[str, Any]) -> PostDTO:
    tags = tuple(t.get("name", "") for t in illust.get("tags", []))
    page_count = int(illust.get("page_count", 1))
    user = illust.get("user") or {}
    return PostDTO(
        platform="pixiv",
        post_id=str(illust["id"]),
        creator_id=str(user.get("id", "")),
        title=illust.get("title", ""),
        post_type=_illust_type(illust.get("type", "illust"), page_count),  # type: ignore[arg-type]
        page_count=page_count,
        tags=tags,
        thumb_url=_thumb_url(illust),
        file_urls=_original_urls(illust),
        meta={
            "creator_name": str(user.get("name", "") or ""),
            "caption": illust.get("caption", ""),
            "create_date": illust.get("create_date"),
            "is_r18": illust.get("x_restrict", 0) == 1,
            "ai": illust.get("illust_ai_type", 0) == 2,
        },
    )


def novel_to_dto(novel: dict[str, Any]) -> PostDTO:
    tags = tuple(t.get("name", "") for t in novel.get("tags", []))
    user = novel.get("user") or {}
    image_urls = novel.get("image_urls") or {}
    cover_url = image_urls.get("large") or image_urls.get("medium") or image_urls.get("square_medium")
    return PostDTO(
        platform="pixiv",
        post_id=str(novel["id"]),
        creator_id=str(user.get("id", "")),
        title=novel.get("title", ""),
        post_type="novel",
        page_count=1,
        tags=tags,
        thumb_url=image_urls.get("square_medium"),
        file_urls=(),
        meta={
            "creator_name": str(user.get("name", "") or ""),
            "caption": novel.get("caption", ""),
            "series": novel.get("series"),
            "text_length": novel.get("text_length"),
            "cover_url": cover_url,
            "language": novel.get("language") or novel.get("lang") or "ja",
        },
    )


async def paginate(api: PixivAppAPI, first: dict[str, Any], key: str, *,
                   max_pages: int = MAX_PAGES, refresh_hook=None) -> AsyncIterator[dict]:
    """自动翻页：按 next_url 的 offset 继续拉，直到为空或达上限。"""
    payload = first
    seen_offsets: set[int] = set()
    for _ in range(max_pages):
        for item in payload.get(key) or []:
            yield item
        offset = PixivAppAPI.next_offset(payload.get("next_url"))
        if offset is None or offset in seen_offsets:
            return
        seen_offsets.add(offset)
        path = urlsplit(payload["next_url"]).path
        params = {k: v[0] for k, v in parse_qs(urlsplit(payload["next_url"]).query).items()}
        payload = await api.get(path, params, refresh_hook=refresh_hook)


async def discover(api: PixivAppAPI, source: SourceSpec, *, refresh_hook=None) -> AsyncIterator[PostDTO]:
    """来源分派（FR-S7：类型+参数显式）。图类来源统一走这里。"""
    pr = source.params
    if source.source_type == "specific_artist":
        first = await api.user_works(pr["user_id"])
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "account_bookmarks":
        first = await api.user_bookmarks(pr.get("user_id", "me"), restrict=pr.get("restrict", "public"))
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "account_follows":
        first = await api.following_new()
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "tag_search":
        first = await api.tag_search(pr["word"], search_target=pr.get("search_target"),
                                     sort=pr.get("sort"), start_date=pr.get("start_date"),
                                     end_date=pr.get("end_date"))
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "ranking":
        first = await api.ranking(pr.get("mode", "day"), date=pr.get("date"))
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "related":
        first = await api.related(pr["illust_id"])
        async for it in paginate(api, first, "illusts", refresh_hook=refresh_hook):
            yield illust_to_dto(it)
    elif source.source_type == "manual_ids":
        for pid in pr["post_ids"]:
            detail = await api.illust_detail(pid)
            illust = detail.get("illust")
            if illust:
                yield illust_to_dto(illust)
    else:
        raise ValueError(f"unknown pixiv source_type: {source.source_type}")


async def discover_novels(api: PixivAppAPI, source: SourceSpec, *, refresh_hook=None) -> AsyncIterator[PostDTO]:
    """小说来源（FR-S2）：画师小说/小说搜索/小说收藏/系列。"""
    pr = source.params
    if source.source_type == "specific_artist_novels":
        first = await api.user_novels(pr["user_id"])
        async for it in paginate(api, first, "novels", refresh_hook=refresh_hook):
            yield novel_to_dto(it)
    elif source.source_type == "novel_search":
        first = await api.novel_search(pr["word"])
        async for it in paginate(api, first, "novels", refresh_hook=refresh_hook):
            yield novel_to_dto(it)
    elif source.source_type == "novel_series":
        first = await api.novel_series(pr["series_id"])
        body = first.get("novel_series_detail") or {}
        for it in body.get("novels") or []:
            yield novel_to_dto(it)
    else:
        raise ValueError(f"unknown novel source_type: {source.source_type}")
