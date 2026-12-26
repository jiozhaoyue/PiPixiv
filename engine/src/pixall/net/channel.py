"""三级通道探测（FR-A7）：app-api SNI 直连 → hosts/nginx 反代 → 代理。

通道清单住配置 [net.probe.channels]（L-01）；探测按清单顺序，首个健康者胜出；
channel=auto 时自动选择，显式指定时只测该类通道。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx


class NoHealthyChannel(RuntimeError):
    """所有配置通道均不可达。"""


@dataclass(frozen=True)
class Channel:
    """一个可用通道：kind 决定 fetch 时的参数拼装方式。"""

    kind: str  # sni_direct | reverse_proxy | proxy
    url: str
    use_proxy: bool = False


def channels_from_config(cfg: dict) -> list[Channel]:
    raw = cfg["net"]["probe"]["channels"]
    out: list[Channel] = []
    for item in raw:
        out.append(Channel(kind=item["kind"], url=item["url"], use_proxy=bool(item.get("use_proxy", False))))
    return out


async def _probe_one(client: httpx.AsyncClient, ch: Channel, timeout: float) -> Channel | None:
    try:
        resp = await client.get(ch.url, timeout=timeout)
        if resp.status_code < 500:
            return ch
        return None
    except Exception:
        return None


async def probe(
    cfg: dict,
    *,
    client: httpx.AsyncClient | None = None,
    timeout: float | None = None,
) -> list[Channel]:
    """按配置顺序探测所有通道，返回健康通道（保持配置顺序）。"""
    timeout = timeout if timeout is not None else cfg["net"]["timeout_seconds"]
    proxy_url = cfg["net"]["proxy_url"]
    own = client is None
    if own:
        client = httpx.AsyncClient(proxy=proxy_url or None)
    try:
        results = await asyncio.gather(*(_probe_one(client, ch, timeout) for ch in channels_from_config(cfg)))
        return [ch for ch in results if ch is not None]
    finally:
        if own:
            await client.aclose()


async def select_channel(cfg: dict, *, client: httpx.AsyncClient | None = None) -> Channel:
    """选择通道：auto=首个健康者；显式 kind=只认该类通道。全部失败抛 NoHealthyChannel。"""
    wanted = cfg["net"]["channel"]
    healthy = await probe(cfg, client=client)
    if wanted != "auto":
        healthy = [ch for ch in healthy if ch.kind == wanted]
    if not healthy:
        raise NoHealthyChannel(f"no healthy channel (wanted={wanted})")
    return healthy[0]
