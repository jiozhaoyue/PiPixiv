"""refresh_token 串行刷新（FR-A3，v1 纪律移植）。

纪律内容：
- 并发 worker 遇到 401/400 时全部走同一把全局锁，**同代令牌只刷新一次**
  （双检：拿到锁后先看 generation 是否已被别人推进）；
- 新 refresh_token 原子写回账号表（pool.write_back_token）；
- 刷新期间其他 worker 挂起等待，醒来后用新令牌重试。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from pixall.accounts.pool import AccountPool
from pixall.storage.orm import Account

logger = logging.getLogger(__name__)

# refresh_callable: (platform, refresh_token) -> dict；至少含 "access_token"，
# 若返回含 "refresh_token" 则一并写回（Pixiv 可能轮换 refresh_token）。
RefreshCallable = Callable[[str, str], Awaitable[dict]]


class TokenRefresher:
    def __init__(self, pool: AccountPool) -> None:
        self._pool = pool
        self._lock = asyncio.Lock()
        self._refreshed_generation: dict[str, int] = {}  # account_id -> 已刷新到的 generation

    async def ensure_fresh(
        self,
        account: Account,
        stale_generation: int,
        refresh_callable: RefreshCallable,
    ) -> None:
        """当 worker 观察到 token_generation == stale_generation 且令牌失效时调用。

        同代只刷一次：锁内若账号 generation 已推进（别人刷过了），直接返回。
        """
        async with self._lock:
            current = self._pool.get(account.id)
            if current is None:
                raise KeyError(f"account not found: {account.id}")
            if current.token_generation != stale_generation:
                return  # 别人已刷新，直接复用
            old_refresh_token = self._pool.get_refresh_token(account.id)
            result = await refresh_callable(current.platform, old_refresh_token)
            if "access_token" not in result:
                raise ValueError("refresh_callable must return access_token")
            new_refresh = result.get("refresh_token", old_refresh_token)
            self._pool.write_back_token(account.id, new_refresh)
            self._refreshed_generation[account.id] = current.token_generation + 1
            logger.info(
                "token refreshed for account %s (gen %d -> %d)",
                account.id,
                current.token_generation,
                current.token_generation + 1,
            )

    async def notify_auth_error(
        self, account: Account, stale_generation: int, refresh_callable: RefreshCallable
    ) -> None:
        """worker 捕获 401/400 时的入口；语义同 ensure_fresh，名字用于调用侧可读性。"""
        await self.ensure_fresh(account, stale_generation, refresh_callable)
