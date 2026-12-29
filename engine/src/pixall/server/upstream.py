"""Pixiv 官方 app-api 透传层（双轨架构浏览态）：

    GET  /upstream/pixiv/{path}  ->  app-api GET（白名单前缀）
    POST /upstream/pixiv/{path}  ->  app-api POST（WRITE_ALLOWED 白名单）
    GET  /pximg/{path}           ->  i.pximg.net + Referer 防盗链

唯一改写：响应体中 pximg 的绝对地址换成 /pximg/ 相对地址。
"""

from __future__ import annotations

import asyncio
import logging
import posixpath
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from pixall.accounts.pool import AccountPool
from pixall.accounts.vault import vault_from_config
from pixall.adapters.pixiv.api_app import APIError, NotFound, PixivAppAPI, RateLimited
from pixall.net.pximg import image_headers

logger = logging.getLogger(__name__)

# 只放行 Pixiv 官方 app-api 的只读端点前缀（禁止任意路径转发，防 SSRF）
UPSTREAM_PREFIXES = ("/v1/", "/v2/", "/v3/")

# 写操作白名单：逐条来自 Pixiv 官方 app-api，未列出的一律拒绝
WRITE_ALLOWED = {
    "/v2/illust/bookmark/add",
    "/v1/illust/bookmark/delete",
    "/v1/user/follow/add",
    "/v1/user/follow/delete",
    "/v1/illust/comment/add",
}
PXIMG_ROUTE = "/pximg/"


def _normalize_path(raw: str) -> str:
    joined = "/" + raw.lstrip("/")
    if ".." in joined.split("/") or "\\" in joined:
        raise HTTPException(400, "invalid path traversal")
    normalized = posixpath.normpath(joined)
    if raw.endswith("/") and not normalized.endswith("/"):
        normalized += "/"
    return normalized


class AppApiSession:
    """进程内复用的 app-api 客户端：一次登录、token 复用、401 自动刷新并回写。"""

    def __init__(self, cfg: dict, session_factory) -> None:
        self.cfg = cfg
        self.session_factory = session_factory
        self._client: httpx.AsyncClient | None = None
        self._api: PixivAppAPI | None = None
        self._account_id: str | None = None
        self._lock = asyncio.Lock()

    async def refresh_hook(self, new_refresh: str) -> None:
        """将轮换后的 refresh_token 原子回写当前会话账号。"""
        if not self._account_id:
            return
        with self.session_factory() as s:
            AccountPool(s, self._vault(), self.cfg).write_back_token(self._account_id, new_refresh)

    async def ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            proxy = (self.cfg.get("net") or {}).get("proxy_url") or None
            self._client = httpx.AsyncClient(
                timeout=self.cfg["net"]["timeout_seconds"],
                proxy=proxy,
                limits=httpx.Limits(max_connections=64, max_keepalive_connections=32),
            )
        return self._client

    def _vault(self):
        return vault_from_config(self.cfg)

    async def api(self) -> PixivAppAPI:
        async with self._lock:
            if self._api is not None:
                return self._api
            with self.session_factory() as s:
                pool = AccountPool(s, self._vault(), self.cfg)
                rows = [a for a in pool.list_accounts() if a.status == "active"]
                if not rows:
                    raise HTTPException(409, "no active account; run `pixall login` first")
                acc = max(rows, key=lambda a: a.health_score)
                refresh = pool.get_refresh_token(acc.id)
            api = PixivAppAPI(self.cfg, refresh, client=await self.ensure_client())
            self._account_id = acc.id
            await api.login(refresh_hook=self.refresh_hook)
            self._api = api
            logger.info("app-api session ready (account=%s)", acc.alias)
            return api

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            self._api = None
            self._account_id = None


def rewrite_image_urls(node: Any, pximg_host: str) -> Any:
    """把响应树里的 pximg 绝对地址换成可同源加载的 /pximg/ 相对地址。"""
    prefix = f"https://{pximg_host}/"
    if isinstance(node, dict):
        return {k: rewrite_image_urls(v, pximg_host) for k, v in node.items()}
    if isinstance(node, list):
        return [rewrite_image_urls(v, pximg_host) for v in node]
    if isinstance(node, str) and node.startswith(prefix):
        return PXIMG_ROUTE + node[len(prefix) :]
    return node


def build_upstream_router(cfg: dict, session_factory) -> tuple[APIRouter, AppApiSession]:
    router = APIRouter()
    state = AppApiSession(cfg, session_factory)
    pximg_host = cfg["net"]["pximg"]["host"]

    @router.get("/upstream/pixiv/{path:path}")
    async def relay(path: str, request: Request) -> JSONResponse:
        upstream_path = _normalize_path(path)
        if not upstream_path.startswith(UPSTREAM_PREFIXES):
            raise HTTPException(404, f"unsupported upstream path: {upstream_path}")
        api = await state.api()
        params: dict[str, Any] = dict(request.query_params)
        try:
            data = await api.get(upstream_path, params, refresh_hook=state.refresh_hook)
        except NotFound as e:
            raise HTTPException(404, f"upstream: {e}") from e
        except RateLimited as e:
            raise HTTPException(429, f"upstream: {e}") from e
        except APIError as e:
            raise HTTPException(502, f"upstream: {e}") from e
        return JSONResponse(rewrite_image_urls(data, pximg_host))

    @router.post("/upstream/pixiv/{path:path}")
    async def relay_write(path: str, request: Request) -> JSONResponse:
        upstream_path = _normalize_path(path)
        if upstream_path not in WRITE_ALLOWED:
            raise HTTPException(403, f"write not allowed: {upstream_path}")
        api = await state.api()
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        try:
            data = await api.post(upstream_path, body, refresh_hook=state.refresh_hook)
        except NotFound as e:
            raise HTTPException(404, f"upstream: {e}") from e
        except RateLimited as e:
            raise HTTPException(429, f"upstream: {e}") from e
        except APIError as e:
            raise HTTPException(502, f"upstream: {e}") from e
        return JSONResponse(rewrite_image_urls(data, pximg_host))

    @router.get("/pximg/{path:path}")
    async def pximg(path: str) -> Response:
        clean_path = _normalize_path(path).lstrip("/")
        client = await state.ensure_client()
        url = f"https://{pximg_host}/{clean_path}"
        resp = await client.get(url, headers=image_headers(cfg))
        if resp.status_code != 200:
            raise HTTPException(resp.status_code, "pximg fetch failed")
        return Response(
            content=resp.content,
            media_type=resp.headers.get("content-type", "image/jpeg"),
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    return router, state
