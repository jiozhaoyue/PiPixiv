"""FANBOX web-api 适配器（FR-S3）：supporting / following / 指定 creator / 单 post。

认证：FANBOXSESSID cookie（浏览器取）；web API 必须带 Origin/Referer 头。
付费内容纪律：只下载已购/可见内容——响应无 body（isRestrained 且未购买）时跳过并记 paid_locked。
全类型：图片（image/imageArticle）、文件附件、视频、音频、小说文本、BOOTH 商品链接。
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import httpx

from pixall.adapters.pixiv.api_app import APIError, NotFound, RateLimited
from pixall.core.ports import PostDTO, SourceSpec


def _raise_for_status(path: str, status_code: int) -> None:
    if status_code == 404:
        raise NotFound(f"fanbox {path}")
    if status_code == 429:
        raise RateLimited(f"fanbox {path} -> HTTP 429")
    if status_code != 200:
        raise APIError(f"fanbox {path} -> HTTP {status_code}")


class FanboxAPI:
    def __init__(
        self, cfg: dict, session_id: str | None = None, *, client: httpx.AsyncClient | None = None
    ) -> None:
        f = cfg["adapters"]["fanbox"]
        self.base = f["api_base"]
        self.origin = f["origin"]  # web API 必须 Origin/Referer 同源
        self.session_id = session_id or os.environ.get(f["session_cookie_env"], "")
        self._client = client
        self._own = client is None

    async def _ensure(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient()
            self._own = True
        return self._client

    async def aclose(self) -> None:
        if self._own and self._client:
            await self._client.aclose()

    def _headers(self) -> dict[str, str]:
        return {
            "Origin": self.origin,
            "Referer": self.origin + "/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PixAll",
            "Cookie": f"FANBOXSESSID={self.session_id}" if self.session_id else "",
        }

    async def _post(self, path: str, data: dict[str, Any] | None = None) -> dict:
        client = await self._ensure()
        resp = await client.post(f"{self.base}{path}", data=data or {}, headers=self._headers())
        _raise_for_status(path, resp.status_code)
        body = resp.json()
        if body.get("error"):
            raise APIError(f"fanbox {path} error: {body.get('message')}")
        return body.get("body", {})

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        client = await self._ensure()
        resp = await client.get(f"{self.base}{path}", params=params, headers=self._headers())
        _raise_for_status(path, resp.status_code)
        body = resp.json()
        if body.get("error"):
            raise APIError(f"fanbox {path} error: {body.get('message')}")
        return body.get("body", {})

    async def creator_id_from_user(self, user_id: str) -> str:
        body = await self._post("/creator.list", {"userId": user_id})
        return body.get("creatorId", "")

    async def list_following(
        self, *, limit: int = 10, max_published_datetime: str | None = None
    ) -> list[dict]:
        data = {"limit": str(limit)}
        if max_published_datetime:
            data["maxPublishedDateTime"] = max_published_datetime
        body = await self._post("/post.listFollowing", data)
        return body.get("items", [])

    async def list_supporting(self, *, limit: int = 10) -> list[dict]:
        body = await self._post("/post.listSupporting", {"limit": str(limit)})
        return body.get("items", [])

    async def list_creator_posts(self, creator_id: str, *, limit: int = 10) -> list[dict]:
        body = await self._post("/post.listCreator", {"creatorId": creator_id, "limit": str(limit)})
        return body.get("items", [])

    async def get_post(self, post_id: str) -> dict:
        return await self._get("/post.get", {"postId": post_id})


def _collect_urls(post_body: dict[str, Any]) -> tuple[str, ...]:
    """聚合一个 post 的全部可下载 URL：图片原图、附件、视频、音频。"""
    urls: list[str] = []
    images = post_body.get("images") or []
    urls += [i.get("originalUrl") for i in images if i.get("originalUrl")]
    image_map = post_body.get("imageMap") or {}
    for block in image_map.values():
        if block.get("originalUrl"):
            urls.append(block["originalUrl"])
    for f in post_body.get("files") or []:
        if f.get("url"):
            urls.append(f["url"])
    for f in (post_body.get("fileMap") or {}).values():
        if f.get("url"):
            urls.append(f["url"])
    video = post_body.get("video")
    if video and video.get("videoUrl"):
        urls.append(video["videoUrl"])
    audio = post_body.get("audio")
    if audio and audio.get("audioUrl"):
        urls.append(audio["audioUrl"])
    return tuple(urls)


def post_to_dto(post: dict[str, Any]) -> PostDTO:
    """post.get 的 body → PostDTO（全类型）。"""
    pid = str(post.get("id", ""))
    ptype_raw = post.get("type", "other")
    ptype = {
        "image": "illust",
        "imageArticle": "manga",
        "file": "file",
        "video": "video",
        "text": "novel",
    }.get(ptype_raw, "other")
    body = post.get("body") or {}
    locked = bool(post.get("isRestrained")) and not body
    return PostDTO(
        platform="fanbox",
        post_id=pid,
        creator_id=str(post.get("creatorId", "")),
        title=post.get("title", ""),
        post_type=ptype,  # type: ignore[arg-type]
        page_count=max(1, len(_collect_urls(body))),
        tags=(),
        thumb_url=post.get("coverImageUrl"),
        file_urls=() if locked else _collect_urls(body),
        meta={
            "paid_locked": locked,
            "fee_required": post.get("feeRequired", 0),
            "published_datetime": post.get("publishedDatetime"),
            "booth_items": [i.get("link", "") for i in (body.get("goods") or [])],
            "cover_url": post.get("coverImageUrl"),
            "novel_text": body.get("text", "") if ptype_raw == "text" else "",
        },
    )


async def discover_fanbox(api: FanboxAPI, source: SourceSpec) -> AsyncIterator[PostDTO]:
    """FANBOX 四来源分派（FR-S3）。"""
    pr = source.params
    if source.source_type == "fanbox_following":
        for item in await api.list_following(limit=int(pr.get("limit", 10))):
            yield post_to_dto(item)
    elif source.source_type == "fanbox_supporting":
        for item in await api.list_supporting(limit=int(pr.get("limit", 10))):
            yield post_to_dto(item)
    elif source.source_type == "fanbox_creator":
        for item in await api.list_creator_posts(pr["creator_id"], limit=int(pr.get("limit", 10))):
            if not item.get("body"):  # 列表接口只给摘要，逐个补全量
                full = await api.get_post(str(item["id"]))
                yield post_to_dto(full)
            else:
                yield post_to_dto(item)
    elif source.source_type == "fanbox_post":
        yield post_to_dto(await api.get_post(pr["post_id"]))
    else:
        raise ValueError(f"unknown fanbox source_type: {source.source_type}")
