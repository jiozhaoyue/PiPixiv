"""P1 核心闭环加固验收测试：注册表、真并发、404/死信分离、小说/EPUB、保险库、/api/v1 鉴权与 Alembic。"""

from __future__ import annotations

import asyncio
import json
import os
import stat
import zipfile
from datetime import UTC
from pathlib import Path

import httpx
import pytest
from ebooklib import epub
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

from pixall.accounts.pool import AccountPool
from pixall.accounts.vault import TokenVault, VaultKeyError
from pixall.adapters.pixiv.api_app import (
    APIError,
    NotFound,
    PixivAppAPI,
    RateLimited,
    parse_webview_novel_html,
)
from pixall.adapters.pixiv.fanbox import FanboxAPI
from pixall.adapters.registry import PlatformRegistry, UnsupportedPlatformError, build_default_registry
from pixall.core.circuit_breaker import CircuitBreaker
from pixall.core.ports import PostDTO
from pixall.download.ingestion import ingest
from pixall.download.jobs import JobRunner
from pixall.download.worker import DownloadWorker, JobControl, pardon_dead, retry_failed
from pixall.net.ratelimit import AsyncRateLimiter
from pixall.rules.scope import RuleSpec
from pixall.server.app import build_openapi_schema, create_app
from pixall.server.events import EventBus
from pixall.storage.engine import (
    build_engine,
    current_revision,
    downgrade_db,
    init_db,
    make_session_factory,
    upgrade_db,
)
from pixall.storage.orm import Base, File, Job, Post

BASE_CFG = {
    "engine": {"scheduling_strategy": "round_robin", "download_workers": 3, "max_retries": 1},
    "breaker": {"max_consecutive_errors": 5},
    "naming": {"template": "{post_id}_p{page}", "dir_template": "{creator_dir}"},
    "net": {
        "timeout_seconds": 5,
        "proxy_url": "",
        "user_agent": "PixAll/test",
        "pximg": {"host": "i.pximg.net", "referer": "https://www.pixiv.net/"},
    },
    "risk": {
        "profile": "aggressive",
        "profiles": {"aggressive": {"interval_seconds": 0.0, "jitter_low": 1.0, "jitter_high": 1.0}},
        "hour_curve": {"enabled": False},
    },
    "accounts": {
        "vault_backend": "aead",
        "vault_key_env": "PIXALL_TEST_TOKEN_KEY",
        "vault_key_file_env": "PIXALL_TEST_TOKEN_KEY_FILE",
        "private_source_types": ["account_follows"],
        "health": {
            "start_score": 100.0,
            "penalty_per_429": 15.0,
            "penalty_per_quota": 0.01,
            "min_score_route": 40.0,
        },
    },
    "adapters": {
        "pixiv": {
            "app_api_base": "https://app-api.test",
            "oauth_base": "https://oauth.test",
            "client_id": "cid",
            "client_secret": "cs",
            "hash_secret": "salt",
            "redirect_uri": "r",
            "user_agent": "UA",
            "search_target_default": "partial_match_for_tags",
            "sort_default": "date_desc",
        },
        "fanbox": {
            "api_base": "https://fanbox-api.test",
            "origin": "https://www.fanbox.cc",
            "session_cookie_env": "PIXALL_FANBOX_SESSID_TEST",
        },
    },
    "postproc": {"ugoira_format": "none", "ffmpeg_bin": "ffmpeg"},
}


def _mem_engine():
    eng = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": ":memory:", "postgres_dsn": "", "mysql_dsn": ""}}
    )
    init_db(eng)
    return eng


# ---------- 1. 平台注册表动态分派 ----------


def test_platform_registry_dispatch_and_unknown():
    reg = build_default_registry()
    assert reg.platforms() == ["fanbox", "pixiv"]
    pixiv_adapter = reg.create("pixiv", BASE_CFG, refresh_token="rt")
    fanbox_adapter = reg.create("fanbox", BASE_CFG, fanbox_session_id="sess")
    assert pixiv_adapter is not None and fanbox_adapter is not None
    with pytest.raises(UnsupportedPlatformError):
        reg.create("unknown_site", BASE_CFG)


def test_job_runner_uses_custom_registry(tmp_path):
    called = []

    class FakeAdapter:
        async def health_check(self, account_id=None):
            return True

        async def discover(self, source):
            called.append(source.platform)
            return [
                PostDTO(
                    platform="custom",
                    post_id="p1",
                    creator_id="c1",
                    title="Hello",
                    post_type="novel",
                    page_count=1,
                    tags=("ok",),
                    meta={"creator_name": "Alice", "novel_text": "正文内容测试"},
                )
            ]

        async def list_creator_posts(self, creator_id):
            return []

        async def get_post(self, post_id):
            raise NotImplementedError

    reg = PlatformRegistry()
    reg.register("custom", lambda cfg, **kw: FakeAdapter())

    eng = _mem_engine()
    sf = make_session_factory(eng)
    with sf() as s:
        job = Job(
            job_type="discover",
            source_platform="custom",
            source_type="manual",
            source_params={},
            status="pending",
        )
        s.add(job)
        s.commit()
        jid = job.id

    runner = JobRunner(BASE_CFG, sf, EventBus(), archive_dir=str(tmp_path), registry=reg)
    result = asyncio.run(runner.run(jid))
    assert called == ["custom"]
    assert result["ok"] == 1 and result["failed"] == 0
    epubs = list(tmp_path.rglob("*.epub"))
    txts = list(tmp_path.rglob("*.txt"))
    assert len(txts) == 1 and txts[0].stat().st_size > 0
    assert len(epubs) == 1 and zipfile.is_zipfile(epubs[0])


# ---------- 2. 真并发 worker + 任务控制 ----------


def test_worker_true_concurrency(tmp_path):
    state = {"active": 0, "peak": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        state["active"] += 1
        state["peak"] = max(state["peak"], state["active"])
        await asyncio.sleep(0.04)
        state["active"] -= 1
        return httpx.Response(200, content=b"ABCD", headers={"Content-Length": "4"})

    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="conc",
                creator_id="10",
                title="C",
                post_type="manga",
                page_count=3,
                file_urls=tuple(f"https://i.pximg.net/c-{i}.jpg" for i in range(3)),
            ),
        )
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        w = DownloadWorker(
            s, BASE_CFG, client, AsyncRateLimiter(0, clock=lambda: 0.0), archive_dir=str(tmp_path)
        )
        stats = asyncio.run(w.run_once())
        assert stats.ok == 3
        assert state["peak"] >= 2  # 证明是真并发而非串行 for 循环


def test_worker_cancel_keeps_items_pending(tmp_path):
    ctrl = JobControl()
    ctrl.cancel()
    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="can1",
                creator_id="10",
                title="C",
                post_type="illust",
                page_count=1,
                file_urls=("https://i.pximg.net/can1.jpg",),
            ),
        )
        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x")))
        w = DownloadWorker(
            s,
            BASE_CFG,
            client,
            AsyncRateLimiter(0, clock=lambda: 0.0),
            archive_dir=str(tmp_path),
            control=ctrl,
        )
        stats = asyncio.run(w.run_once())
        assert stats.canceled == 1 and stats.ok == 0
        f = s.execute(select(File)).scalar_one()
        assert f.status == "pending"


# ---------- 3. 404 保留本地绝版 + pardon_dead + 规则入队拦截 ----------


def test_worker_404_preserves_existing_file_and_pardon_dead(tmp_path):
    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        p, files = ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="keep1",
                creator_id="1",
                title="Keep",
                post_type="illust",
                page_count=1,
                file_urls=("https://i.pximg.net/keep1.jpg",),
            ),
        )
        existing = tmp_path / "kept.jpg"
        existing.write_bytes(b"precious")
        files[0].local_path = str(existing)
        s.commit()

        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
        w = DownloadWorker(
            s,
            BASE_CFG,
            client,
            AsyncRateLimiter(0, clock=lambda: 0.0),
            breaker=CircuitBreaker(max_consecutive_errors=1),
            archive_dir=str(tmp_path),
        )
        stats = asyncio.run(w.run_once())
        assert stats.cloud_deleted == 1 and stats.dead == 0
        assert existing.read_bytes() == b"precious"
        assert p.cloud_status == "deleted"
        assert files[0].status == "downloaded"

        # 另一条死信只能经 pardon_dead 特赦，不能被 retry_failed 触碰
        _, dead_files = ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="dead2",
                creator_id="1",
                title="Dead",
                post_type="illust",
                page_count=1,
                file_urls=("https://i.pximg.net/dead2.jpg",),
            ),
        )
        dead_files[0].status = "dead"
        dead_files[0].retry_count = 5
        s.commit()
        assert retry_failed(s) == 0
        assert dead_files[0].status == "dead"
        assert pardon_dead(s) == 1
        assert dead_files[0].status == "pending" and dead_files[0].retry_count == 0


def test_ingest_vetoes_blacklist_rule():
    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        dto = PostDTO(
            platform="pixiv",
            post_id="bad1",
            creator_id="1",
            title="Bad",
            post_type="illust",
            page_count=1,
            tags=("banned",),
            file_urls=("https://i.pximg.net/bad1.jpg",),
        )
        rules = [RuleSpec(mode="black", rule_type="tag", rule_value="banned", scope="global")]
        post, files = ingest(s, dto, rules=rules)
        assert post is None and files == []
        assert s.execute(select(Post)).all() == []


# ---------- 4. 小说正文 /webview/v2/novel + 禁 0 字节伪装成功 ----------


def test_webview_novel_parse_and_api_fetch():
    payload = {"id": "99", "title": "Story", "text": "第一段\n\n第二段", "userName": "Author"}
    html = f"<script>window.pixiv = {{novel: ({json.dumps(payload, ensure_ascii=False)}), isOwnWork: false}};</script>"
    parsed = parse_webview_novel_html(html)
    assert parsed["text"] == "第一段\n\n第二段"

    with pytest.raises(APIError):
        parse_webview_novel_html("<html>broken</html>")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/webview/v2/novel"
        assert request.url.params.get("id") == "99"
        return httpx.Response(200, text=html)

    api = PixivAppAPI(BASE_CFG, "rt", client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    data = asyncio.run(api.novel_text("99"))
    assert data["userName"] == "Author"


def test_worker_novel_fails_instead_of_empty_file(tmp_path):
    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="nov-empty",
                creator_id="7",
                title="Empty",
                post_type="novel",
                page_count=1,
            ),
        )
        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
        w = DownloadWorker(
            s, BASE_CFG, client, AsyncRateLimiter(0, clock=lambda: 0.0), archive_dir=str(tmp_path)
        )
        stats = asyncio.run(w.run_once())
        assert stats.ok == 0 and stats.failed == 1
        assert list(tmp_path.rglob("*.txt")) == []


def test_worker_novel_downloads_and_builds_epub(tmp_path):
    eng = _mem_engine()
    with make_session_factory(eng)() as s:
        ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="nov-1",
                creator_id="7",
                title="Rain",
                post_type="novel",
                page_count=1,
                meta={"creator_name": "Kana"},
            ),
        )

        async def fetch_novel(nid: str):
            return {
                "text": "雨落下来。\n\n故事开始。",
                "userName": "Kana",
                "language": "zh",
                "seriesTitle": "短篇集",
            }

        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
        w = DownloadWorker(
            s,
            BASE_CFG,
            client,
            AsyncRateLimiter(0, clock=lambda: 0.0),
            archive_dir=str(tmp_path),
            novel_text_fetcher=fetch_novel,
        )
        stats = asyncio.run(w.run_once())
        assert stats.ok == 1 and stats.postproc_ok == 1
        epubs = list(tmp_path.rglob("*.epub"))
        assert len(epubs) == 1
        book = epub.read_epub(str(epubs[0]))
        assert book.get_metadata("DC", "title")[0][0] == "Rain"


# ---------- 5. AEAD/keyring 保险库 ----------


def test_vault_key_file_permissions_and_tamper(tmp_path):
    key_file = tmp_path / "vault.key"
    key_file.write_text("strong-key-value", encoding="utf-8")
    if os.name == "posix":
        os.chmod(key_file, 0o644)
        with pytest.raises(VaultKeyError):
            TokenVault(key_file=str(key_file), backend="aead")
        os.chmod(key_file, 0o600)
        assert stat.S_IMODE(key_file.stat().st_mode) == 0o600

    v = TokenVault(key_file=str(key_file), backend="aead")
    sealed = v.seal("super-secret-refresh")
    tampered = sealed[:-4] + ("AAAA" if not sealed.endswith("AAAA") else "BBBB")
    with pytest.raises(ValueError):
        v.open(tampered)


def test_vault_keyring_backend_roundtrip_and_delete():
    store: dict[tuple[str, str], str] = {}

    class FakeKeyring:
        def set_password(self, service, user, secret):
            store[(service, user)] = secret

        def get_password(self, service, user):
            return store.get((service, user))

        def delete_password(self, service, user):
            store.pop((service, user), None)

    v = TokenVault("", backend="keyring", keyring_backend=FakeKeyring(), keyring_service="pixall-test")
    sealed = v.seal("tok-in-keyring")
    assert sealed.startswith("keyring:pixall-test:")
    assert "tok-in-keyring" not in sealed
    assert v.open(sealed) == "tok-in-keyring"
    v.delete(sealed)
    assert not store


# ---------- 6. /api/v1/* 安全边界 + Alembic 迁移 ----------


def test_server_fail_closed_cors_and_bearer_auth(tmp_path):
    cfg = {
        **BASE_CFG,
        "storage": {
            "backend": "sqlite",
            "sqlite_path": str(tmp_path / "auth.db"),
            "postgres_dsn": "",
            "mysql_dsn": "",
        },
        "server": {
            "host": "0.0.0.0",
            "port": 4001,
            "role": "server",
            "cors_origins": [],
            "api_token_env": "PIXALL_TEST_API_TOK",
        },
    }
    # 缺失 vault key → 拒绝启动
    with pytest.raises(VaultKeyError):
        create_app(cfg, vault=TokenVault("", backend="aead"))
    # 通配 CORS → 拒绝启动
    bad_cors = {**cfg, "server": {**cfg["server"], "cors_origins": ["*"], "api_token": "tok"}}
    with pytest.raises(ValueError, match="wildcard CORS"):
        create_app(bad_cors, vault=TokenVault("k"))
    # 远程模式缺失 API Token → 拒绝启动
    with pytest.raises(ValueError, match="bearer token"):
        create_app(cfg, vault=TokenVault("k"))

    ok_cfg = {**cfg, "server": {**cfg["server"], "api_token": "secret-token"}}
    app = create_app(ok_cfg, vault=TokenVault("k"))
    client = TestClient(app)

    r_unauth = client.get("/api/v1/status")
    assert r_unauth.status_code == 401
    assert set(r_unauth.json().keys()) == {"code", "message", "detail", "request_id"}

    r_auth = client.get("/api/v1/status", headers={"Authorization": "Bearer secret-token"})
    assert r_auth.status_code == 200
    assert r_auth.json()["jobs_total"] == 0

    # 路径穿越拦截
    r_trav = client.get(
        "/upstream/pixiv/v1/../../etc/passwd", headers={"Authorization": "Bearer secret-token"}
    )
    assert r_trav.status_code in (400, 404)


def test_alembic_upgrade_downgrade_roundtrip(tmp_path):
    db_path = tmp_path / "mig.db"
    eng = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": str(db_path), "postgres_dsn": "", "mysql_dsn": ""}}
    )
    assert current_revision(eng) is None
    upgrade_db(eng, "head")
    assert current_revision(eng) == "0001_initial_schema"
    tables = set(inspect(eng).get_table_names())
    assert set(Base.metadata.tables.keys()).issubset(tables)
    downgrade_db(eng, "base")
    assert current_revision(eng) is None
    tables_after_down = set(inspect(eng).get_table_names()) - {"alembic_version"}
    assert not tables_after_down
    upgrade_db(eng, "head")
    assert current_revision(eng) == "0001_initial_schema"


# ---------- 7. token 轮换回写、FANBOX 异常分类、SQLite 并发参数与 OpenAPI 契约 ----------


def test_upstream_relay_refreshes_token_on_401(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXALL_TEST_TOKEN_KEY", "test-master-key")
    cfg = {
        **BASE_CFG,
        "storage": {
            "backend": "sqlite",
            "sqlite_path": str(tmp_path / "up.db"),
            "postgres_dsn": "",
            "mysql_dsn": "",
        },
    }
    eng = build_engine(cfg)
    init_db(eng)
    sf = make_session_factory(eng)
    vault = TokenVault("test-master-key", backend="aead")
    with sf() as s:
        acc = AccountPool(s, vault, cfg).register("main", "rt-initial")

    calls = {"get": 0, "oauth": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            calls["oauth"] += 1
            return httpx.Response(
                200,
                json={"access_token": f"at-{calls['oauth']}", "refresh_token": f"rt-{calls['oauth']}"},
            )
        if request.url.path == "/v1/user/illusts":
            calls["get"] += 1
            if calls["get"] == 1:
                return httpx.Response(401, json={"error": {"message": "expired"}})
            assert request.headers.get("Authorization") == "Bearer at-2"
            return httpx.Response(200, json={"illusts": []})
        return httpx.Response(404)

    app = create_app(cfg, vault=vault)
    app.state.upstream._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        resp = client.get("/upstream/pixiv/v1/user/illusts?user_id=1")
    assert resp.status_code == 200 and resp.json() == {"illusts": []}
    assert calls["oauth"] == 2 and calls["get"] == 2
    with sf() as s:
        assert AccountPool(s, vault, cfg).get_refresh_token(acc.id) == "rt-2"


def test_job_runner_login_refresh_hook_writes_back_token(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXALL_TEST_TOKEN_KEY", "test-master-key")
    cfg = {
        **BASE_CFG,
        "storage": {
            "backend": "sqlite",
            "sqlite_path": str(tmp_path / "job.db"),
            "postgres_dsn": "",
            "mysql_dsn": "",
        },
    }
    eng = build_engine(cfg)
    init_db(eng)
    sf = make_session_factory(eng)
    vault = TokenVault("test-master-key", backend="aead")
    with sf() as s:
        acc = AccountPool(s, vault, cfg).register("runner-acc", "rt-old")
        job = Job(
            job_type="discover",
            source_platform="fake",
            source_type="account_follows",
            source_params={},
            account_id=acc.id,
            status="pending",
        )
        s.add(job)
        s.commit()
        jid = job.id

    class FakeApi:
        async def login(self, *, refresh_hook=None):
            if refresh_hook:
                await refresh_hook("rt-rotated")
            return {"access_token": "at", "refresh_token": "rt-rotated"}

    class FakeAdapter:
        def __init__(self):
            self._api = FakeApi()
            self.app_api = self._api

        async def health_check(self, account_id=None):
            return True

        async def discover(self, source):
            return []

        async def list_creator_posts(self, creator_id):
            return []

        async def get_post(self, post_id):
            raise NotImplementedError

    reg = PlatformRegistry()
    reg.register("fake", lambda *_a, **_kw: FakeAdapter())
    runner = JobRunner(cfg, sf, EventBus(), archive_dir=str(tmp_path), registry=reg)
    asyncio.run(runner.run(jid))
    with sf() as s:
        assert AccountPool(s, vault, cfg).get_refresh_token(acc.id) == "rt-rotated"


def test_fanbox_http_error_classification():
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("postId") == "404":
            return httpx.Response(404)
        if request.url.params.get("postId") == "429":
            return httpx.Response(429)
        return httpx.Response(500)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    api = FanboxAPI(BASE_CFG, session_id="sess", client=client)
    with pytest.raises(NotFound):
        asyncio.run(api.get_post("404"))
    with pytest.raises(RateLimited):
        asyncio.run(api.get_post("429"))
    with pytest.raises(APIError):
        asyncio.run(api.get_post("500"))


def test_sqlite_wal_and_busy_timeout_enabled(tmp_path):
    db_path = tmp_path / "wal.db"
    eng = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": str(db_path), "postgres_dsn": "", "mysql_dsn": ""}}
    )
    try:
        with eng.connect() as conn:
            mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            busy = conn.execute(text("PRAGMA busy_timeout")).scalar()
            fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert str(mode).lower() == "wal"
        assert int(busy) >= 5000
        assert int(fk) == 1
    finally:
        eng.dispose()


def test_openapi_schema_matches_committed_contract():
    contract_path = Path(__file__).resolve().parents[1] / "openapi.json"
    committed = json.loads(contract_path.read_text(encoding="utf-8"))
    generated = build_openapi_schema(BASE_CFG)
    assert generated == committed
    assert "/api/v1/jobs" in generated["paths"]
    assert "/api/v1/rules" in generated["paths"]
    assert "/api/v1/events" in generated["paths"]
    assert "/upstream/pixiv/{path}" in generated["paths"]
    for path, methods in generated["paths"].items():
        if not path.startswith("/api/v1/"):
            continue
        for method, spec in methods.items():
            ok_schema = spec["responses"]["200"]["content"]["application/json"]["schema"]
            assert ok_schema, f"missing typed response schema for {method.upper()} {path}"


def test_server_library_pagination_rules_crud_and_events(tmp_path):
    from datetime import datetime, timedelta

    cfg = {
        **BASE_CFG,
        "storage": {
            "backend": "sqlite",
            "sqlite_path": str(tmp_path / "lib.db"),
            "postgres_dsn": "",
            "mysql_dsn": "",
        },
        "server": {"host": "127.0.0.1", "port": 4001, "role": "standalone", "cors_origins": []},
    }
    app = create_app(cfg, vault=TokenVault("k"))
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    with app.state.session_factory() as s:
        p_old, f_old = ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="old-fail",
                creator_id="1",
                title="OldFail",
                post_type="illust",
                page_count=1,
                file_urls=("https://i.pximg.net/old.jpg",),
            ),
        )
        p_new, f_new = ingest(
            s,
            PostDTO(
                platform="pixiv",
                post_id="new-ok",
                creator_id="1",
                title="NewOk",
                post_type="illust",
                page_count=1,
                file_urls=("https://i.pximg.net/new.jpg",),
            ),
        )
        p_old.updated_at = t0
        f_old[0].status = "failed"
        p_new.updated_at = t0 + timedelta(hours=1)
        f_new[0].status = "downloaded"
        s.commit()

    with TestClient(app) as client:
        # 过滤须发生在 SQL 分页之前：较旧的 failed 作品仍应在第 1 页命中且 total == 1
        r_lib = client.get("/api/v1/library?file_status=failed&limit=1&offset=0")
        assert r_lib.status_code == 200
        lib_data = r_lib.json()
        assert lib_data["total"] == 1
        assert [it["post_id"] for it in lib_data["items"]] == ["old-fail"]

        # 规则单条 CRUD 与重复/缺失错误码
        r_add = client.post(
            "/api/v1/rules",
            json={"mode": "black", "rule_type": "tag", "rule_value": "ai-gen", "scope": "global"},
        )
        assert r_add.status_code == 200
        rule_id = r_add.json()["id"]
        assert (
            client.post(
                "/api/v1/rules",
                json={"mode": "black", "rule_type": "tag", "rule_value": "ai-gen", "scope": "global"},
            ).status_code
            == 409
        )
        r_list = client.get("/api/v1/rules?mode=black&scope=global")
        assert r_list.status_code == 200 and len(r_list.json()) == 1
        assert client.delete(f"/api/v1/rules/{rule_id}").json() == {"deleted": True, "id": rule_id}
        assert client.delete(f"/api/v1/rules/{rule_id}").status_code == 404

        # 非法规则格式应返回 400 而非 500
        assert client.get("/api/v1/rules/export?fmt=nope").status_code == 400
        assert client.post("/api/v1/rules/import", json={"fmt": "nope", "content": ""}).status_code == 400

        # 事件轮询兜底应返回刚产生的规则事件
        r_events = client.get("/api/v1/events?limit=10")
        assert r_events.status_code == 200
        kinds = [e["kind"] for e in r_events.json()["items"]]
        assert "rules.added" in kinds and "rules.deleted" in kinds


def test_pool_write_back_updates_last_refresh_at():
    eng = _mem_engine()
    sf = make_session_factory(eng)
    vault = TokenVault("test-master-key", backend="aead")
    with sf() as s:
        pool = AccountPool(s, vault, BASE_CFG)
        view = pool.register("acc-ts", "rt-1")
        acc_before = pool.get(view.id)
        assert acc_before is not None and acc_before.last_refresh_at is None
        pool.write_back_token(view.id, "rt-2")
        acc_after = pool.get(view.id)
        assert acc_after is not None
        assert acc_after.last_refresh_at is not None
        assert acc_after.token_generation == 1
        assert pool.get_refresh_token(view.id) == "rt-2"
