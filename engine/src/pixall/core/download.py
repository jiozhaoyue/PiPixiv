"""单文件下载：breaker 守护 + 完整性校验 + .part 原子替换。

fetcher 以回调注入（v2 手法），网络栈（httpx 异步版）落地后可在不改 worker 的前提下替换。
"""

from __future__ import annotations

import logging
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

from pixall.core.circuit_breaker import CircuitBreaker
from pixall.core.verify import verify_content_length

logger = logging.getLogger(__name__)

# fetcher 协议：fetcher(url, dest_path) -> (ok, expected_size_or_None, error_or_None)
FetchResult = tuple[bool, int | None, str | None]
Fetcher = Callable[[str, str], FetchResult]


@dataclass
class DownloadResult:
    ok: bool
    path: str | None = None
    error: str | None = None


@dataclass
class DownloadStats:
    ok: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)


def stdlib_fetch(
    url: str,
    dest_path: str,
    *,
    timeout: float = 30.0,
    headers: dict | None = None,
) -> FetchResult:
    """默认 fetcher：stdlib urllib，无额外依赖；供测试与最小运行使用。"""
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 — 已知 URL 源
        status = getattr(resp, "status", None) or resp.getcode()
        if status != 200:
            return False, None, f"HTTP {status}"
        expected = int(resp.headers.get("Content-Length", "-1"))
        tmp = dest_path + ".part"
        try:
            with open(tmp, "wb") as f:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
            os.replace(tmp, dest_path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        return True, (expected if expected > 0 else None), None


def download_one(
    url: str,
    dest_path: str,
    *,
    fetcher: Fetcher | None = None,
    breaker: CircuitBreaker | None = None,
) -> DownloadResult:
    """下载单个文件。

    成功 → DownloadResult(ok=True, path=dest_path)
    失败 → DownloadResult(ok=False, error=...)；不抛（worker 负责状态机）
    """
    if breaker is not None:
        breaker.guard()
    fetch: Fetcher = fetcher or stdlib_fetch
    try:
        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        ok, expected, err = fetch(url, dest_path)
        if not ok:
            if breaker is not None:
                breaker.record_failure()
            return DownloadResult(ok=False, error=err)
        if not verify_content_length(dest_path, expected):
            if breaker is not None:
                breaker.record_failure()
            return DownloadResult(ok=False, error="content-length mismatch")
        if breaker is not None:
            breaker.record_success()
        return DownloadResult(ok=True, path=dest_path)
    except Exception as exc:  # noqa: BLE001 — 下载边界，转 DownloadResult
        logger.warning("download failed %s: %s", url, exc)
        if breaker is not None:
            breaker.record_failure()
        return DownloadResult(ok=False, error=str(exc))
