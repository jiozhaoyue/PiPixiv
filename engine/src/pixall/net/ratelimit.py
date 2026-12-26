"""拟人化限速器（FR-A5/A6）：基准间隔 × 风控档位倍率 × 时段曲线 × 抖动。

时钟与睡眠器可注入（可测性）；全部参数来自配置 [risk.*]（L-01）。
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from collections.abc import Callable as Fn
from datetime import datetime


class AsyncRateLimiter:
    """全局串行限速：acquire() 保证相邻两次请求间隔 >= 当前应得间隔。"""

    def __init__(
        self,
        base_interval: float,
        *,
        jitter_low: float = 1.0,
        jitter_high: float = 1.5,
        hour_curve: dict[int, float] | None = None,
        clock: Fn[[], float] = time.monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: random.Random | None = None,
    ) -> None:
        if base_interval < 0:
            raise ValueError("base_interval must be >= 0")
        self._base = base_interval
        self._jitter_low = jitter_low
        self._jitter_high = jitter_high
        self._hour_curve = hour_curve or {}
        self._clock = clock
        self._sleeper = sleeper
        self._rng = rng or random.Random()
        self._last: float | None = None
        self._lock = asyncio.Lock()

    def current_interval(self, *, wall_hour: int | None = None) -> float:
        """当前应得间隔 = 基准 × 抖动 × 时段倍率。"""
        jitter = self._rng.uniform(self._jitter_low, self._jitter_high)
        if wall_hour is None:
            wall_hour = datetime.now().hour
        curve = self._hour_curve.get(wall_hour, 1.0)
        return max(0.0, self._base * jitter * curve)

    async def acquire(self) -> float:
        """等待至可发请求；返回本次实际等待秒数（0 表示无需等待）。"""
        async with self._lock:
            now = self._clock()
            wait = 0.0
            if self._last is not None:
                interval = self.current_interval()
                wait = max(0.0, self._last + interval - now)
                if wait > 0:
                    await self._sleeper(wait)
            self._last = self._clock()
            return wait


def limiter_from_config(cfg: dict, *, hour_now: int | None = None) -> AsyncRateLimiter:
    """按 [risk] profile 组装限速器（时段曲线开关随配置）。"""
    profile_name = cfg["risk"]["profile"]
    profile = cfg["risk"]["profiles"][profile_name]
    curve_cfg = cfg["risk"]["hour_curve"]
    curve: dict[int, float] | None = None
    if curve_cfg.get("enabled", False):
        curve = {int(k): float(v) for k, v in curve_cfg.items() if k != "enabled"}
        if hour_now is not None:
            # 测试注入：把曲线收敛到指定小时的倍率，避免时钟相关断言抖动
            factor = curve.get(hour_now, 1.0)
            curve = {h: factor for h in range(24)}
    return AsyncRateLimiter(
        float(profile["interval_seconds"]),
        jitter_low=float(profile["jitter_low"]),
        jitter_high=float(profile["jitter_high"]),
        hour_curve=curve,
    )
