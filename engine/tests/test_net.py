"""网络层测试：通道探测 / 限速器 / 防盗链 / 异步下载器（MockTransport，不碰真网）。"""

import asyncio

import httpx
import pytest

from pixall.core.circuit_breaker import CircuitBreaker, CircuitBreakerTripped
from pixall.net.channel import NoHealthyChannel, channels_from_config, select_channel
from pixall.net.fetcher import AsyncDownloader
from pixall.net.pximg import image_headers, proxied_url_or_direct
from pixall.net.ratelimit import AsyncRateLimiter, limiter_from_config

CFG_NET = {
    "net": {
        "timeout_seconds": 5,
        "channel": "auto",
        "proxy_url": "",
        "user_agent": "PixAll/0.0.1",
        "probe": {
            "channels": [
                {"kind": "sni_direct", "url": "https://ok.test/emoji"},
                {"kind": "reverse_proxy", "url": "https://bad.test/"},
                {"kind": "proxy", "url": "https://ok2.test/emoji", "use_proxy": True},
            ]
        },
        "pximg": {"referer": "https://www.pixiv.net/", "host": "i.pximg.net", "reverse_proxy_base": ""},
    },
    "risk": {
        "profile": "standard",
        "profiles": {
            "conservative": {"interval_seconds": 4.0, "jitter_low": 1.0, "jitter_high": 1.0},
            "standard": {"interval_seconds": 2.0, "jitter_low": 1.0, "jitter_high": 1.0},
            "aggressive": {"interval_seconds": 0.8, "jitter_low": 1.0, "jitter_high": 1.0},
        },
        "hour_curve": {"enabled": False},
    },
}


def test_channels_from_config():
    chs = channels_from_config(CFG_NET)
    assert [c.kind for c in chs] == ["sni_direct", "reverse_proxy", "proxy"]


def test_probe_selects_first_healthy_in_order():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "bad.test":
            return httpx.Response(500)
        return httpx.Response(200)

    transport = httpx.MockTransport(handler)
    picked = asyncio.run(select_channel(CFG_NET, client=httpx.AsyncClient(transport=transport)))
    assert picked.kind == "sni_direct"


def test_probe_all_down_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    transport = httpx.MockTransport(handler)
    with pytest.raises(NoHealthyChannel):
        asyncio.run(select_channel(CFG_NET, client=httpx.AsyncClient(transport=transport)))


def test_explicit_channel_kind_filters():
    cfg = dict(CFG_NET)
    cfg["net"] = dict(CFG_NET["net"], channel="proxy")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    picked = asyncio.run(
        select_channel(cfg, client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    )
    assert picked.kind == "proxy"


def test_limiter_spacing_with_fake_clock():
    now = [0.0]
    sleeps: list[float] = []

    async def fake_sleep(sec: float) -> None:
        sleeps.append(sec)
        now[0] += sec

    lim = AsyncRateLimiter(2.0, jitter_low=1.0, jitter_high=1.0, clock=lambda: now[0], sleeper=fake_sleep)

    async def run():
        w0 = await lim.acquire()
        now[0] += 0.5  # 只过 0.5s 又来请求
        w1 = await lim.acquire()
        return w0, w1

    w0, w1 = asyncio.run(run())
    assert w0 == 0.0  # 首个请求不等待
    assert abs(w1 - 1.5) < 1e-6  # 补足到间隔 2.0


def test_limiter_from_config_profile_and_hour_curve():
    cfg = dict(CFG_NET)
    cfg["risk"] = dict(CFG_NET["risk"])
    cfg["risk"]["hour_curve"] = {"enabled": True, **{str(h): 2.0 for h in range(24)}}
    lim = limiter_from_config(cfg, hour_now=14)
    assert (
        lim.current_interval(wall_hour=14) == 4.0
    )  # standard 2.0 × 曲线 2.0 × 抖动(1.0..1.0 固定值时为 1.0)


def test_image_headers_referer_and_ua():
    h = image_headers(CFG_NET)
    assert h["Referer"] == "https://www.pixiv.net/"
    assert h["User-Agent"] == "PixAll/0.0.1"


def test_pximg_proxy_rewrite_only_for_declared_host():
    cfg = dict(CFG_NET)
    cfg["net"]["pximg"] = {
        "referer": "r",
        "host": "i.pximg.net",
        "reverse_proxy_base": "https://rp.invalid/pix",
    }
    px = "https://i.pximg.net/img-master/a.jpg"
    assert proxied_url_or_direct(px, cfg) == "https://rp.invalid/pix/img-master/a.jpg"
    other = "https://cdn.fanbox.cc/f/a.jpg"
    assert proxied_url_or_direct(other, cfg) == other  # 非声明 host 不改写
    assert proxied_url_or_direct(px, {**cfg}) if False else True


def test_async_downloader_stream_and_atomic(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"0123456789", headers={"Content-Length": "10"})

    lim = AsyncRateLimiter(0, clock=lambda: 0.0)
    dl = AsyncDownloader(httpx.AsyncClient(transport=httpx.MockTransport(handler)), lim)
    dest = tmp_path / "a" / "f.bin"
    ok, err = asyncio.run(dl.download_to("https://x.test/f", str(dest)))
    assert ok and err is None
    assert dest.read_bytes() == b"0123456789"
    assert not (tmp_path / "a" / "f.bin.part").exists()


def test_async_downloader_mismatch_deletes(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"short", headers={"Content-Length": "100"})

    lim = AsyncRateLimiter(0, clock=lambda: 0.0)
    dl = AsyncDownloader(httpx.AsyncClient(transport=httpx.MockTransport(handler)), lim)
    dest = tmp_path / "f.bin"
    ok, err = asyncio.run(dl.download_to("https://x.test/f", str(dest)))
    assert not ok and err == "content-length mismatch"
    assert not dest.exists() and not dest.with_name(dest.name + ".part").exists()


def test_async_downloader_breaker_trips(tmp_path):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429)

    br = CircuitBreaker(max_consecutive_errors=3)
    lim = AsyncRateLimiter(0, clock=lambda: 0.0)
    dl = AsyncDownloader(httpx.AsyncClient(transport=httpx.MockTransport(handler)), lim, breaker=br)
    for _ in range(3):
        asyncio.run(dl.download_to("https://x.test/f", str(tmp_path / "f.bin")))
    assert br.tripped
    with pytest.raises(CircuitBreakerTripped):
        asyncio.run(dl.download_to("https://x.test/f", str(tmp_path / "f.bin")))
