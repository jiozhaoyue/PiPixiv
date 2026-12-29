"""Pixiv App-API 客户端（httpx 原生，替代 pixivpy 的自有实现）。

- 签名头 X-Client-Time/X-Client-Hash（accounts.oauth._auth_headers）；
- Bearer access_token；401 时回调 refresh 协程（TokenRefresher 串行纪律）后重试一次；
- 端点全部来自配置 [adapters.pixiv]；分页通过 next_url 的 offset 提取。
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx

from pixall.accounts.oauth import refresh_token as oauth_refresh

logger = logging.getLogger(__name__)

# refresh 回调签名：(refresh_token) -> dict（返回新 token 响应，含 access_token/refresh_token）
RefreshHook = Callable[[str], Awaitable[dict]]

_NOVEL_WEBVIEW_MARKER = re.compile(r"\bnovel\s*:\s*\(")
_NOVEL_WEBVIEW_PLAIN = re.compile(r"\bnovel\s*:\s*")
_NOVEL_VIEWER_VERSION = "20221031_ai"


def parse_webview_novel_html(html: str) -> dict[str, Any]:
    """从 /webview/v2/novel HTML 响应中提取内嵌 novel JSON 对象。"""
    for pattern in (_NOVEL_WEBVIEW_MARKER, _NOVEL_WEBVIEW_PLAIN):
        match = pattern.search(html)
        if not match:
            continue
        start = match.end()
        while start < len(html) and html[start].isspace():
            start += 1
        if start < len(html) and html[start] == "{":
            try:
                data, _ = json.JSONDecoder().raw_decode(html, start)
            except json.JSONDecodeError as exc:
                raise APIError(f"failed to decode webview novel json: {exc}") from exc
            if isinstance(data, dict) and "text" in data:
                return data
    raise APIError("webview novel payload not found in HTML response")


class PixivAppAPI:
    def __init__(
        self, cfg: dict, refresh_token_value: str, *, client: httpx.AsyncClient | None = None
    ) -> None:
        self.cfg = cfg
        self.p = cfg["adapters"]["pixiv"]
        self._client = client
        self._own_client = client is None
        self.access_token: str | None = None
        self.refresh_token_value = refresh_token_value

    async def __aenter__(self) -> PixivAppAPI:
        if self._client is None:
            await self._ensure_client()
        return self

    async def __aexit__(self, *exc) -> None:
        if self._own_client and self._client:
            await self._client.aclose()

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            proxy = (self.cfg.get("net") or {}).get("proxy_url") or None
            self._client = httpx.AsyncClient(proxy=proxy)
            self._own_client = True
        return self._client

    async def login(self, *, refresh_hook: RefreshHook | None = None) -> dict:
        """refresh_token → access_token（登录即刷新，Pixiv 不支持密码登录）。"""
        client = await self._ensure_client()
        resp = await oauth_refresh(self.cfg, self.refresh_token_value, client=client)
        self.access_token = resp.get("access_token")
        new_refresh = resp.get("refresh_token")
        if new_refresh and new_refresh != self.refresh_token_value:
            self.refresh_token_value = new_refresh
            if refresh_hook:
                await refresh_hook(new_refresh)
        return resp

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": self.p["user_agent"], "App-OS": "android", "App-OS-Version": "11"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    @staticmethod
    def next_offset(next_url: str | None) -> int | None:
        if not next_url:
            return None
        qs = parse_qs(urlsplit(next_url).query)
        off = qs.get("offset", [None])[0]
        return int(off) if off is not None else None

    async def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        refresh_hook: RefreshHook | None = None,
        _retried: bool = False,
    ) -> dict:
        """GET app-api 端点；401 时触发刷新回调并重试一次（v1 自动重刷纪律）。"""
        client = await self._ensure_client()
        url = f"{self.p['app_api_base']}{path}"
        resp = await client.get(url, params=params, headers=self._headers())
        if resp.status_code == 401 and not _retried and refresh_hook:
            logger.info("app-api 401, refreshing token")
            await self._renew(refresh_hook)
            return await self.get(path, params, refresh_hook=refresh_hook, _retried=True)
        if resp.status_code == 429:
            raise RateLimited("app-api 429")
        if resp.status_code == 404:
            raise NotFound(path)
        if resp.status_code != 200:
            raise APIError(f"{path} -> HTTP {resp.status_code}")
        return resp.json()

    async def post(
        self,
        path: str,
        body: dict[str, Any] | None = None,
        *,
        refresh_hook: RefreshHook | None = None,
        _retried: bool = False,
    ) -> dict:
        """POST app-api（写操作：收藏/关注）；401 时刷新重试一次，与 GET 同纪律。"""
        client = await self._ensure_client()
        url = f"{self.p['app_api_base']}{path}"
        headers = self._headers()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        resp = await client.post(url, data=body or {}, headers=headers)
        if resp.status_code == 401 and not _retried and refresh_hook:
            logger.info("app-api 401 on POST, refreshing token")
            await self._renew(refresh_hook)
            return await self.post(path, body, refresh_hook=refresh_hook, _retried=True)
        if resp.status_code == 429:
            raise RateLimited(f"app-api 429 ({path})")
        if resp.status_code == 404:
            raise NotFound(path)
        if resp.status_code >= 400:
            raise APIError(f"{path} -> HTTP {resp.status_code}")
        if not resp.content:
            return {}
        try:
            return resp.json()
        except ValueError:
            return {}

    async def _renew(self, refresh_hook: RefreshHook | None) -> None:
        """刷新 access_token 并把新的 refresh_token 原子回写。"""
        client = await self._ensure_client()
        resp_refresh = await oauth_refresh(self.cfg, self.refresh_token_value, client=client)
        self.access_token = resp_refresh.get("access_token")
        new_refresh = resp_refresh.get("refresh_token")
        if new_refresh and new_refresh != self.refresh_token_value:
            self.refresh_token_value = new_refresh
            if refresh_hook:
                await refresh_hook(new_refresh)

    # ---- 端点封装（来源矩阵的原料） ----

    async def user_works(self, user_id: int | str, offset: int = 0) -> dict:
        return await self.get("/v1/user/illusts", {"user_id": user_id, "offset": offset})

    async def user_bookmarks(self, user_id: int | str, restrict: str = "public", offset: int = 0) -> dict:
        return await self.get(
            "/v1/user/bookmarks/illust", {"user_id": user_id, "restrict": restrict, "offset": offset}
        )

    async def following_new(self, offset: int = 0) -> dict:
        return await self.get("/v2/illust/follow", {"offset": offset})

    async def tag_search(
        self,
        word: str,
        *,
        search_target: str | None = None,
        sort: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        offset: int = 0,
    ) -> dict:
        p = self.p
        params: dict[str, Any] = {
            "word": word,
            "search_target": search_target or p["search_target_default"],
            "sort": sort or p["sort_default"],
            "offset": offset,
        }
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        return await self.get("/v1/search/illust", params)

    async def ranking(self, mode: str = "day", date: str | None = None, offset: int = 0) -> dict:
        params: dict[str, Any] = {"mode": mode, "offset": offset}
        if date:
            params["date"] = date
        return await self.get("/v1/ranking", params)

    async def related(self, illust_id: int | str, offset: int = 0) -> dict:
        return await self.get("/v1/illust/related", {"illust_id": illust_id, "offset": offset})

    async def illust_detail(self, illust_id: int | str) -> dict:
        return await self.get("/v1/illust/detail", {"illust_id": illust_id})

    async def user_novels(self, user_id: int | str, offset: int = 0) -> dict:
        return await self.get("/v1/user/novels", {"user_id": user_id, "offset": offset})

    async def novel_search(self, word: str, offset: int = 0) -> dict:
        return await self.get("/v1/search/novel", {"word": word, "offset": offset})

    async def novel_series(self, series_id: int | str, offset: int = 0) -> dict:
        return await self.get("/v2/novel/series", {"series_id": series_id, "offset": offset})

    async def novel_detail(self, novel_id: int | str) -> dict:
        return await self.get("/v1/novel/detail", {"novel_id": novel_id})

    async def novel_text(
        self,
        novel_id: int | str,
        *,
        refresh_hook: RefreshHook | None = None,
        _retried: bool = False,
    ) -> dict[str, Any]:
        """获取小说正文（官方现代端点 /webview/v2/novel，返回解析后的 novel dict）。"""
        client = await self._ensure_client()
        url = f"{self.p['app_api_base']}/webview/v2/novel"
        params = {"id": str(novel_id), "viewer_version": _NOVEL_VIEWER_VERSION}
        resp = await client.get(url, params=params, headers=self._headers())
        if resp.status_code == 401 and not _retried and refresh_hook:
            logger.info("webview novel 401, refreshing token")
            await self._renew(refresh_hook)
            return await self.novel_text(novel_id, refresh_hook=refresh_hook, _retried=True)
        if resp.status_code == 429:
            raise RateLimited(f"webview novel 429 ({novel_id})")
        if resp.status_code == 404:
            raise NotFound(f"/webview/v2/novel?id={novel_id}")
        if resp.status_code != 200:
            raise APIError(f"/webview/v2/novel -> HTTP {resp.status_code}")
        return parse_webview_novel_html(resp.text)


class APIError(RuntimeError):
    pass


class RateLimited(APIError):
    """429：worker 侧转为熔断计数与健康分扣账。"""


class NotFound(APIError):
    """404：明确删除，标 dead/绝版（v1 纪律：仅 404 才标 deleted）。"""
