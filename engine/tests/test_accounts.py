"""账号域测试：TokenVault / 账号池路由 / 串行刷新 / 健康分。"""

import asyncio

import pytest
from sqlalchemy import select

from pixall.accounts.health import HealthState, record_429, record_success, routable, score_of
from pixall.accounts.pool import AccountPool
from pixall.accounts.refresh import TokenRefresher
from pixall.accounts.vault import TokenVault
from pixall.storage.engine import build_engine, init_db, make_session_factory

HEALTH_CFG = {"start_score": 100.0, "penalty_per_429": 15.0, "penalty_per_quota": 0.01, "min_score_route": 40.0}
POOL_CFG = {"accounts": {"vault_key_env": "PIXALL_TOKEN_KEY",
                         "private_source_types": ["account_follows", "account_bookmarks"],
                         "health": HEALTH_CFG}}


def _factory():
    engine = build_engine({"storage": {"backend": "sqlite", "sqlite_path": ":memory:",
                                       "postgres_dsn": "", "mysql_dsn": ""}})
    init_db(engine)
    return make_session_factory(engine)


def test_vault_roundtrip_and_mask():
    v = TokenVault("secret")
    sealed = v.seal("refresh-token-abc")
    assert sealed.startswith("aead:v1:")
    assert v.open(sealed) == "refresh-token-abc"
    assert TokenVault.mask("refresh-token-abc") == "***-abc"
    assert "refresh-token-abc" not in sealed
    # Fail-Closed：无密钥且禁用 keyring 时严禁解封或退回明文
    with pytest.raises(ValueError):
        TokenVault("", backend="aead").open(sealed)
    with pytest.raises(ValueError):
        TokenVault("", backend="aead").seal("raw")
    with pytest.raises(ValueError):
        v.open("plain:leaked")


def test_pool_register_and_route_public():
    factory = _factory()
    with factory() as s:
        pool = AccountPool(s, TokenVault("k"), POOL_CFG)
        a = pool.register("main", "tok1")
        b = pool.register("alt", "tok2")
        assert pool.route_for_source("tag_search") is not None
        assert a.id != b.id


def test_pool_private_source_requires_binding():
    factory = _factory()
    with factory() as s:
        pool = AccountPool(s, TokenVault("k"), POOL_CFG)
        acc = pool.register("me", "tok")
        with pytest.raises(ValueError):
            pool.route_for_source("account_follows")  # 私有来源无绑定 → 拒绝
        got = pool.route_for_source("account_follows", account_id=acc.id)
        assert got.id == acc.id


def test_pool_route_prefers_healthier_and_skips_low_score():
    factory = _factory()
    with factory() as s:
        pool = AccountPool(s, TokenVault("k"), POOL_CFG)
        weak = pool.register("weak", "t1")
        strong = pool.register("strong", "t2")
        for _ in range(4):
            pool.record_request_429(weak.id)  # 100 - 4*15 = 40 → 边缘
        pool.record_request_429(weak.id)      # 25 < 40 → 不可路由
        assert pool.route_for_source("ranking").id == strong.id
        weak_row = s.execute(select(_account_ref()).where(_account_ref().alias == "weak")).scalar_one()
        assert weak_row.consecutive_429 == 5


def _account_ref():
    from pixall.storage.orm import Account
    return Account


def test_health_score_math():
    st = HealthState(score=100.0)
    assert score_of(st, HEALTH_CFG) == 100.0
    record_429(st, HEALTH_CFG)
    assert abs(score_of(st, HEALTH_CFG) - 84.99) < 1e-9  # 429 惩罚 15 + 配量惩罚 0.01
    record_success(st, HEALTH_CFG)
    assert st.consecutive_429 == 0
    st.quota_used = 2000
    assert score_of(st, HEALTH_CFG) < 100.0  # 配量惩罚生效
    assert not routable(HealthState(score=39.0), HEALTH_CFG)
    assert routable(HealthState(score=40.0), HEALTH_CFG)


def test_serial_refresh_same_generation_only_once():
    """v1 纪律核心：并发 401 下，同代令牌只触发一次真实刷新。"""
    factory = _factory()
    refresh_calls = {"n": 0}

    async def fake_refresh(platform: str, refresh_token: str) -> dict:
        refresh_calls["n"] += 1
        await asyncio.sleep(0.01)
        return {"access_token": "AT", "refresh_token": refresh_token + "-R"}

    async def scenario():
        with factory() as s:
            pool = AccountPool(s, TokenVault("k"), POOL_CFG)
            acc = pool.register("me", "tok")
            refresher = TokenRefresher(pool)
            stale_gen = pool.get(acc.id).token_generation
            await asyncio.gather(*(
                refresher.notify_auth_error(pool.get(acc.id), stale_gen, fake_refresh)
                for _ in range(5)
            ))
            row = pool.get(acc.id)
            return refresh_calls["n"], row.token_generation, pool.get_refresh_token(acc.id)

    n, gen, tok = asyncio.run(scenario())
    assert n == 1              # 只刷一次
    assert gen == 1            # generation 推进
    assert tok == "tok-R"      # 新 refresh_token 已原子写回


def test_serial_refresh_next_generation_skips():
    factory = _factory()

    async def fake_refresh(platform: str, refresh_token: str) -> dict:
        return {"access_token": "AT"}

    async def scenario():
        with factory() as s:
            pool = AccountPool(s, TokenVault("k"), POOL_CFG)
            acc = pool.register("me", "tok")
            refresher = TokenRefresher(pool)
            pool.write_back_token(acc.id, "tok2")  # 有人刷过了：gen 0→1
            stale_gen = 0
            await refresher.ensure_fresh(pool.get(acc.id), stale_gen, fake_refresh)
            return pool.get_refresh_token(acc.id)

    assert asyncio.run(scenario()) == "tok2"  # 双检发现代次已变，不再刷
