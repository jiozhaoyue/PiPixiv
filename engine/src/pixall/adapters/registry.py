"""平台适配器注册表：核心层/执行器/CLI 仅按 platform 动态分派，严禁硬编码单一平台。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from pixall.core.ports import PlatformAdapter

AdapterFactory = Callable[..., PlatformAdapter]


class UnsupportedPlatformError(ValueError):
    """未注册的目标平台。"""


class PlatformRegistry:
    """可扩展平台适配器注册表。"""

    def __init__(self) -> None:
        self._factories: dict[str, AdapterFactory] = {}

    def register(self, platform: str, factory: AdapterFactory) -> None:
        key = platform.strip().lower()
        if not key:
            raise ValueError("platform name must not be empty")
        self._factories[key] = factory

    def get(self, platform: str) -> AdapterFactory:
        key = platform.strip().lower()
        factory = self._factories.get(key)
        if factory is None:
            known = ", ".join(sorted(self._factories)) or "(none)"
            raise UnsupportedPlatformError(f"unsupported platform {platform!r}; registered: {known}")
        return factory

    def create(
        self,
        platform: str,
        cfg: dict[str, Any],
        *,
        refresh_token: str | None = None,
        fanbox_session_id: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> PlatformAdapter:
        factory = self.get(platform)
        return factory(
            cfg,
            refresh_token=refresh_token,
            fanbox_session_id=fanbox_session_id,
            client=client,
        )

    def platforms(self) -> list[str]:
        return sorted(self._factories)


def _pixiv_factory(
    cfg: dict[str, Any],
    *,
    refresh_token: str | None = None,
    fanbox_session_id: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> PlatformAdapter:
    from pixall.adapters.pixiv.adapter import PixivAdapter

    return PixivAdapter(
        cfg,
        refresh_token_value=refresh_token,
        fanbox_session_id=fanbox_session_id,
        client=client,
    )


def _fanbox_factory(
    cfg: dict[str, Any],
    *,
    refresh_token: str | None = None,
    fanbox_session_id: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> PlatformAdapter:
    from pixall.adapters.pixiv.adapter import PixivAdapter

    # FANBOX 优先使用显式 session；未传时退回环境变量（由 FanboxAPI 读取）。
    sess = fanbox_session_id if fanbox_session_id is not None else (refresh_token or "")
    return PixivAdapter(cfg, fanbox_session_id=sess, client=client)


def build_default_registry() -> PlatformRegistry:
    """构造内建平台注册表（pixiv / fanbox）。"""
    reg = PlatformRegistry()
    reg.register("pixiv", _pixiv_factory)
    reg.register("fanbox", _fanbox_factory)
    return reg
