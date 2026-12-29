"""PixivAdapter：PlatformAdapter 一期完全体，组合 app-api + FANBOX 两通道。"""

from __future__ import annotations

import httpx

from pixall.adapters.pixiv.api_app import PixivAppAPI
from pixall.adapters.pixiv.fanbox import FanboxAPI, discover_fanbox
from pixall.adapters.pixiv.sources import discover, discover_novels
from pixall.core.ports import PostDTO, SourceSpec


class PixivAdapter:
    """组合式适配器。图类来源走 app-api（Bearer），FANBOX 走 web-api（cookie）。"""

    def __init__(
        self,
        cfg: dict,
        refresh_token_value: str | None = None,
        fanbox_session_id: str | None = None,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.cfg = cfg
        self._client = client
        self._api: PixivAppAPI | None = None
        self._fanbox: FanboxAPI | None = None
        if refresh_token_value:
            self._api = PixivAppAPI(cfg, refresh_token_value, client=client)
        if fanbox_session_id is not None:
            self._fanbox = FanboxAPI(cfg, fanbox_session_id, client=client)

    @property
    def app_api(self) -> PixivAppAPI:
        if self._api is None:
            raise ValueError("PixivAdapter constructed without refresh_token: app-api unavailable")
        return self._api

    @property
    def fanbox_api(self) -> FanboxAPI:
        if self._fanbox is None:
            raise ValueError("PixivAdapter constructed without fanbox session: fanbox unavailable")
        return self._fanbox

    async def health_check(self, account_id: str | None = None) -> bool:
        own_client = False
        if self._client is not None:
            client = self._client
        elif self._api is not None:
            client = await self._api._ensure_client()
        else:
            client = httpx.AsyncClient()
            own_client = True
        try:
            resp = await client.get(f"{self.cfg['adapters']['pixiv']['app_api_base']}/v1/emoji", timeout=10)
            return resp.status_code < 500
        except Exception:
            return False
        finally:
            if own_client:
                await client.aclose()

    async def discover(self, source: SourceSpec) -> list[PostDTO]:
        if source.platform == "fanbox":
            return [p async for p in discover_fanbox(self.fanbox_api, source)]
        if source.source_type in ("specific_artist_novels", "novel_search", "novel_series"):
            return [p async for p in discover_novels(self.app_api, source)]
        return [p async for p in discover(self.app_api, source)]

    async def list_creator_posts(self, creator_id: str) -> list[PostDTO]:
        from pixall.core.ports import SourceSpec as _S

        return await self.discover(
            _S(platform="pixiv", source_type="specific_artist", params={"user_id": creator_id})
        )

    async def get_post(self, post_id: str) -> PostDTO:
        detail = await self.app_api.illust_detail(post_id)
        from pixall.adapters.pixiv.sources import illust_to_dto

        return illust_to_dto(detail["illust"])

    async def get_novel_text(self, novel_id: str, *, refresh_hook=None) -> dict:
        """获取 Pixiv 小说正文与元数据（经 /webview/v2/novel）。"""
        return await self.app_api.novel_text(novel_id, refresh_hook=refresh_hook)
