"""账号池服务（FR-A1）：登记/选用/路由。

路由纪律（v1 语义）：
- 公共目标（tag_search/ranking 等）动态路由给健康分达标的任意活跃账号；
- 私有目标（account_follows/account_bookmarks，清单来自配置 [accounts].private_source_types）
  必须显式绑定 account_id，禁止跨账号执行（防数据污染）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from pixall.accounts.health import HealthState, record_429, record_success, routable
from pixall.accounts.vault import TokenVault, vault_from_config
from pixall.storage.orm import Account, utcnow


@dataclass(frozen=True)
class AccountView:
    id: str
    platform: str
    alias: str
    status: str
    token_masked: str
    health_score: float


class AccountPool:
    def __init__(self, session: Session, vault: TokenVault | None = None, cfg: dict | None = None) -> None:
        self.session = session
        self.cfg = cfg or {}
        self.vault = vault or vault_from_config(self.cfg)

    # ---------- 登记 / 查询 ----------

    def register(self, alias: str, refresh_token: str, *, platform: str = "pixiv") -> AccountView:
        existing = self.session.execute(select(Account).where(Account.alias == alias)).scalar_one_or_none()
        if existing:
            raise ValueError(f"account alias already exists: {alias}")
        acc = Account(
            platform=platform,
            alias=alias,
            sealed_token=self.vault.seal(refresh_token),
            token_masked=TokenVault.mask(refresh_token),
            status="active",
            health_score=float(self._health_cfg()["start_score"]),
        )
        self.session.add(acc)
        self.session.commit()
        return self.view(acc)

    def list_accounts(self) -> list[AccountView]:
        rows = self.session.execute(select(Account).order_by(Account.created_at.asc())).scalars().all()
        return [self.view(a) for a in rows]

    def delete_account(self, account_id: str) -> None:
        acc = self._require(account_id)
        sealed = acc.sealed_token
        self.session.delete(acc)
        self.session.commit()
        self.vault.delete(sealed)

    def get(self, account_id: str) -> Account | None:
        return self.session.get(Account, account_id)

    def view(self, acc: Account) -> AccountView:
        return AccountView(
            id=acc.id,
            platform=acc.platform,
            alias=acc.alias,
            status=acc.status,
            token_masked=acc.token_masked,
            health_score=acc.health_score,
        )

    # ---------- 令牌存取 ----------

    def get_refresh_token(self, account_id: str) -> str:
        acc = self._require(account_id)
        if acc.status != "active":
            raise ValueError(f"account not active: {acc.alias}")
        return self.vault.open(acc.sealed_token)

    def write_back_token(self, account_id: str, refresh_token: str) -> None:
        """刷新后原子写回（v1 纪律：新 refresh_token 立即落库）。"""
        acc = self._require(account_id)
        acc.sealed_token = self.vault.seal(refresh_token)
        acc.token_masked = TokenVault.mask(refresh_token)
        acc.token_generation += 1
        acc.last_refresh_at = utcnow()
        self.session.commit()

    # ---------- 路由（FR-A1） ----------

    def route_for_source(self, source_type: str, *, account_id: str | None = None) -> Account:
        """为来源任务选账号。

        私有来源：必须显式给 account_id（调用侧绑定），且账号必须 active。
        公共来源：健康分达标的活跃账号中取最高分；无合格者抛错。
        """
        private = set(self._cfg_list("private_source_types"))
        if source_type in private:
            if not account_id:
                raise ValueError(f"private source {source_type!r} requires bound account_id")
            acc = self._require(account_id)
            if acc.status != "active":
                raise ValueError(f"bound account not active: {acc.alias}")
            return acc
        rows = self.session.execute(select(Account).where(Account.status == "active")).scalars().all()
        candidates = [
            a
            for a in rows
            if routable(
                HealthState(score=a.health_score, quota_used=a.quota_used, consecutive_429=a.consecutive_429),
                self._health_cfg(),
            )
        ]
        if not candidates:
            raise ValueError("no routable active account (all below min_score_route?)")
        return max(candidates, key=lambda a: a.health_score)

    # ---------- 健康事件（FR-A2） ----------

    def record_request_success(self, account_id: str) -> float:
        acc = self._require(account_id)
        st = self._state_of(acc)
        acc.health_score = record_success(st, self._health_cfg())
        acc.quota_used = st.quota_used
        acc.consecutive_429 = st.consecutive_429
        self.session.commit()
        return acc.health_score

    def record_request_429(self, account_id: str) -> float:
        acc = self._require(account_id)
        st = self._state_of(acc)
        acc.health_score = record_429(st, self._health_cfg())
        acc.quota_used = st.quota_used
        acc.consecutive_429 = st.consecutive_429
        acc.last_429_at = st.last_429_at
        self.session.commit()
        return acc.health_score

    # ---------- 内部 ----------

    def _require(self, account_id: str) -> Account:
        acc = self.get(account_id)
        if acc is None:
            raise KeyError(f"account not found: {account_id}")
        return acc

    def _state_of(self, acc: Account) -> HealthState:
        return HealthState(
            score=acc.health_score,
            quota_used=acc.quota_used,
            consecutive_429=acc.consecutive_429,
            last_429_at=acc.last_429_at,
        )

    def _health_cfg(self) -> dict[str, Any]:
        return self.cfg.get("accounts", {}).get("health") or {
            "start_score": 100.0,
            "penalty_per_429": 15.0,
            "penalty_per_quota": 0.01,
            "min_score_route": 40.0,
        }

    def _cfg_list(self, key: str) -> list[str]:
        return self.cfg.get("accounts", {}).get(key, ["account_follows", "account_bookmarks"])
