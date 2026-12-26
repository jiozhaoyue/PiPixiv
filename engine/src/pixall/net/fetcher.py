"""异步下载器（M0.3 核心）：限速 + 熔断 + 防盗链头 + .part 原子落盘 + 完整性校验。

httpx 客户端由外部注入（通道选择结果决定 proxy 参数），测试用 MockTransport。
"""

from __future__ import annotations

import os
from collections.abc import Callable

import httpx

from pixall.core.circuit_breaker import CircuitBreaker, CircuitBreakerTripped
from pixall.core.verify import verify_content_length
from pixall.net.ratelimit import AsyncRateLimiter


class AsyncDownloader:
    def __init__(
        self,
        client: httpx.AsyncClient,
        limiter: AsyncRateLimiter,
        breaker: CircuitBreaker | None = None,
        headers_factory: Callable[[], dict[str, str]] | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._client = client
        self._limiter = limiter
        self._breaker = breaker
        self._headers_factory = headers_factory
        self._timeout = timeout

    async def download_to(
        self,
        url: str,
        dest_path: str,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[bool, str | None]:
        """下载到 dest_path。返回 (ok, error)。

        失败不抛（worker 负责状态机）；熔断跳闸（CircuitBreakerTripped）向上传播，
        worker 必须停止消费（防雪崩纪律）。
        """
        if self._breaker is not None:
            self._breaker.guard()  # 已跳闸 → 直接抛，停止消费
        await self._limiter.acquire()
        headers: dict[str, str] = {}
        if self._headers_factory:
            headers.update(self._headers_factory())
        if extra_headers:
            headers.update(extra_headers)
        tmp = dest_path + ".part"
        try:
            os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
            expected: int | None = None
            async with self._client.stream("GET", url, headers=headers, timeout=self._timeout) as resp:
                if resp.status_code != 200:
                    # 404 为云端资源删除信号，不计入熔断器错误，避免错杀整批队列
                    if self._breaker is not None and resp.status_code != 404:
                        self._breaker.record_failure()
                    return False, f"HTTP {resp.status_code}"
                cl = resp.headers.get("Content-Length")
                expected = int(cl) if cl and cl.isdigit() else None
                with open(tmp, "wb") as f:
                    async for chunk in resp.aiter_bytes(65536):
                        f.write(chunk)
            if not verify_content_length(tmp, expected):
                if self._breaker is not None:
                    self._breaker.record_failure()
                return False, "content-length mismatch"
            os.replace(tmp, dest_path)
            if self._breaker is not None:
                self._breaker.record_success()
            return True, None
        except CircuitBreakerTripped:
            raise
        except Exception as exc:  # noqa: BLE001 — 下载边界，转 (ok, error)
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            if self._breaker is not None:
                self._breaker.record_failure()
            return False, str(exc)
