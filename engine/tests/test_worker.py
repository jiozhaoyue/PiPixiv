"""下载 worker 端到端测试（MockTransport + sqlite + tmp 归档）：断点/幂等/死信/命名。"""

import asyncio

import httpx
import pytest
from sqlalchemy import select

from pixall.core.circuit_breaker import CircuitBreaker, CircuitBreakerTripped
from pixall.download.ingestion import ingest
from pixall.download.worker import DownloadWorker
from pixall.net.ratelimit import AsyncRateLimiter
from pixall.storage.engine import build_engine, init_db, make_session_factory
from pixall.storage.orm import DownloadHistory, File

CFG = {
    "engine": {"scheduling_strategy": "round_robin", "download_workers": 2, "max_retries": 2},
    "breaker": {"max_consecutive_errors": 5},
    "naming": {"template": "%image_id%_p%page%", "dir_template": "{creator_dir}"},
    "net": {
        "timeout_seconds": 5,
        "proxy_url": "",
        "user_agent": "PixAll/test",
        "pximg": {"host": "i.pximg.net", "referer": "https://www.pixiv.net/"},
    },
}


def _session():
    engine = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": ":memory:", "postgres_dsn": "", "mysql_dsn": ""}}
    )
    init_db(engine)
    return make_session_factory(engine)()


def _mk_dto(pid="1001", pages=2):
    from pixall.core.ports import PostDTO

    return PostDTO(
        platform="pixiv",
        post_id=pid,
        creator_id="42",
        title="Title",
        post_type="illust",
        page_count=pages,
        tags=("t",),
        file_urls=tuple(f"https://i.pximg.net/{pid}-p{i}.jpg" for i in range(pages)),
        thumb_url="https://i.pximg.net/t.jpg",
    )


def _worker(s, transport, archive_dir, breaker=None, queue=None):
    client = httpx.AsyncClient(transport=transport)
    lim = AsyncRateLimiter(0, clock=lambda: 0.0)
    return DownloadWorker(
        s,
        CFG,
        client,
        lim,
        breaker=breaker or CircuitBreaker(max_consecutive_errors=5),
        archive_dir=archive_dir,
        postproc_queue=queue,
    )


def test_worker_downloads_pages_and_writes_sidecar(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "i.pximg.net":
            assert request.headers.get("Referer") == "https://www.pixiv.net/"  # 防盗链头
            return httpx.Response(200, content=b"DATA" * 5, headers={"Content-Length": "20"})
        return httpx.Response(404)

    s = _session()
    ingest(s, _mk_dto())
    w = _worker(s, httpx.MockTransport(handler), str(tmp_path))
    stats = asyncio.run(w.run_once())
    assert stats.ok == 2 and stats.failed == 0
    files = s.execute(select(File)).scalars().all()
    assert all(f.status == "downloaded" for f in files)
    # 命名：模板 + 画师目录
    f0 = [f for f in files if f.page == 0][0]
    assert "42/1001_p0.jpg" in f0.local_path.replace("\\", "/")
    assert (tmp_path / "42" / "1001_p0.jpg").exists()
    # sidecar 双写
    assert (tmp_path / "42" / "works_metadata.json").exists()
    assert (tmp_path / "42" / "1001.json").exists()
    # 下载历史
    hist = s.execute(select(DownloadHistory)).scalars().all()
    assert len(hist) == 2
    # 后处理入队
    assert len(w.queue) == 2


def test_worker_history_idempotent(tmp_path):
    def handler(request):
        return httpx.Response(200, content=b"D" * 4, headers={"Content-Length": "4"})

    s = _session()
    ingest(s, _mk_dto())
    w = _worker(s, httpx.MockTransport(handler), str(tmp_path))
    asyncio.run(w.run_once())
    # 再次入库同一作品 → 历史拦截，不生成 pending
    ingest(s, _mk_dto())
    pending = s.execute(select(File).where(File.status == "pending")).scalars().all()
    assert not pending


def test_worker_resume_partial(tmp_path):
    """页级断点：p0 成功 p1 失败 → 重跑只补 p1。"""
    state = {"fail_first": True}

    def handler(request: httpx.Request) -> httpx.Response:
        if "p0" in request.url.path:
            return httpx.Response(200, content=b"D" * 4, headers={"Content-Length": "4"})
        if state["fail_first"]:
            state["fail_first"] = False
            return httpx.Response(500)
        return httpx.Response(200, content=b"D" * 4, headers={"Content-Length": "4"})

    s = _session()
    ingest(s, _mk_dto())
    w = _worker(s, httpx.MockTransport(handler), str(tmp_path))
    s1 = asyncio.run(w.run_once())
    assert s1.ok == 1 and s1.failed == 1
    from pixall.download.worker import retry_failed

    assert retry_failed(s) == 1
    w2 = _worker(
        s,
        httpx.MockTransport(lambda r: httpx.Response(200, content=b"D" * 4, headers={"Content-Length": "4"})),
        str(tmp_path),
    )
    s2 = asyncio.run(w2.run_once())
    assert s2.ok == 1 and s2.failed == 0  # 只补 p1
    assert len(w2.queue) == 1


def test_worker_dead_after_max_retries(tmp_path):
    from pixall.download.worker import retry_failed

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    s = _session()
    ingest(s, _mk_dto("dead1", 1))
    w = _worker(s, httpx.MockTransport(handler), str(tmp_path))
    # 三轮运行：retry 1 (failed) -> retry_failed -> retry 2 (failed) -> retry_failed -> retry 3 > max_retries(2) -> dead
    for idx in range(3):
        asyncio.run(w.run_once())
        if idx < 2:
            assert retry_failed(s) == 1
    f = s.execute(select(File)).scalar_one()
    assert f.status == "dead" and f.retry_count == 3


def test_worker_404_marks_cloud_deleted_not_dead(tmp_path):
    from pixall.download.worker import retry_failed
    from pixall.storage.orm import Post

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    s = _session()
    ingest(s, _mk_dto("gone1", 1))
    w = _worker(
        s, httpx.MockTransport(handler), str(tmp_path), breaker=CircuitBreaker(max_consecutive_errors=1)
    )
    stats = asyncio.run(w.run_once())
    f = s.execute(select(File)).scalar_one()
    p = s.execute(select(Post)).scalar_one()
    assert p.cloud_status == "deleted"
    assert f.status == "failed"  # 404 不进死信 dead
    assert f.retry_count == 0
    assert stats.dead == 0 and stats.cloud_deleted == 1
    assert not w.breaker.tripped  # 404 不触发熔断器
    assert retry_failed(s) == 0  # 通用重试不触碰已删除作品


def test_worker_breaker_stops_batch(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    s = _session()
    ingest(s, _mk_dto("burst", 5))
    w = _worker(
        s, httpx.MockTransport(handler), str(tmp_path), breaker=CircuitBreaker(max_consecutive_errors=3)
    )
    with pytest.raises(CircuitBreakerTripped):
        asyncio.run(w.run_once())
    dead = s.execute(select(File).where(File.status == "dead")).scalars().all()
    assert len(dead) <= 2  # 熔断在 3 次失败后跳闸，不会把 5 页全错杀


def test_round_robin_interleaves_creators(tmp_path):
    def handler(r):
        return httpx.Response(200, content=b"D" * 4, headers={"Content-Length": "4"})

    s = _session()
    ingest(s, _mk_dto("aa1", 2))  # creator 42
    from pixall.core.ports import PostDTO

    ingest(
        s,
        PostDTO(
            platform="pixiv",
            post_id="bb1",
            creator_id="99",
            title="T",
            post_type="illust",
            page_count=2,
            tags=(),
            file_urls=("https://i.pximg.net/bb1-p0.jpg", "https://i.pximg.net/bb1-p1.jpg"),
        ),
    )
    w = _worker(s, httpx.MockTransport(handler), str(tmp_path))
    batch = w.claim_pending()
    order = [post.creator_id for _f, post in batch]
    assert order[0] != order[1]  # RR: 42, 99 交错
