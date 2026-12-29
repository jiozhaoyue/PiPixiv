"""后处理 + 快照 + serve 测试：ugoira(fake runner) / EPUB / TXT / snapshot / FastAPI ASGI。"""

import zipfile

from pixall.core.ports import PostDTO
from pixall.download.ingestion import ingest
from pixall.download.snapshot import apply_update, detect_update
from pixall.postproc.novel_epub import write_epub
from pixall.postproc.novel_txt import write_novel_txt
from pixall.postproc.ugoira import build_concat_file, build_ffmpeg_args, convert, load_delays
from pixall.storage.engine import build_engine, init_db, make_session_factory

# ---------- ugoira ----------


def test_ugoira_convert_with_fake_runner(tmp_path):
    zip_path = tmp_path / "u.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        for i in range(3):
            z.writestr(f"{i:06d}.jpg", b"frame")
    delays = [100, 200, 150]
    captured = {}

    def runner(args):
        captured["args"] = args
        return 0

    out = tmp_path / "u.webm"
    ok = convert(str(zip_path), delays, str(out), fmt="webm", runner=runner)
    assert ok and "u.webm" in captured["args"][0] or "u.webm" in " ".join(captured["args"])
    args = captured["args"]
    assert args[0] == "ffmpeg" and "-f" in args and "concat" in args
    assert "-c:v" in args and "libvpx-vp9" in args


def test_ugoira_delays_and_concat(tmp_path):
    assert load_delays({"delays": [100, 250]}) == [100, 250]
    assert load_delays({"frames": [{"delay": 80}, {"delay": 120}]}) == [80, 120]
    frames = tmp_path / "fr"
    frames.mkdir()
    (frames / "000000.jpg").write_bytes(b"x")
    (frames / "000001.jpg").write_bytes(b"x")
    concat = build_concat_file(str(frames), [100, 250], 2)
    text = open(concat, encoding="utf-8").read()
    assert "000000.jpg" in text and "duration 0.250" in text


def test_ugoira_args_formats(tmp_path):
    for fmt, codec in [("webm", "libvpx-vp9"), ("mp4", "libx264")]:
        args = build_ffmpeg_args(
            "ffmpeg", str(tmp_path / "c.txt"), str(tmp_path / f"o.{fmt}"), fmt, str(tmp_path)
        )
        assert codec in args


# ---------- EPUB / TXT ----------


def test_epub_valid_zip_and_structure(tmp_path):
    from ebooklib import epub

    out = tmp_path / "book.epub"
    cover = tmp_path / "cover.png"
    # 1x1 合法 PNG 字节
    cover.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    write_epub(
        str(out),
        title="我的小说",
        creator="画师",
        chapters=[
            {"title": "第一章", "text": "你好。\n\n第二段。"},
            {"title": "第二章", "text": "正文<特殊>字符"},
        ],
        cover_path=str(cover),
        language="ja",
        series="测试系列",
    )
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert names[0] == "mimetype"
        assert z.read("mimetype") == b"application/epub+zip"
        opf = next(z.read(n).decode() for n in names if n.endswith(".opf"))
        assert "<dc:language>ja</dc:language>" in opf
        assert "cover" in opf
        ch = next(z.read(n).decode() for n in names if n.endswith("ch0002.xhtml"))
        assert "正文&lt;特殊&gt;字符" in ch  # 转义

    book = epub.read_epub(str(out))
    assert book.get_metadata("DC", "title")[0][0] == "我的小说"
    assert book.get_metadata("DC", "language")[0][0] == "ja"
    item_ids = {item.get_id() for item in book.get_items()}
    assert "cover-img" in item_ids or any("cover" in i for i in item_ids)


def test_novel_txt(tmp_path):
    out = tmp_path / "sub" / "novel.txt"
    write_novel_txt(str(out), title="T", creator="C", chapters=[{"title": "ch1", "text": " line1 \n line2 "}])
    text = out.read_text(encoding="utf-8")
    assert "◆ ch1" in text and "line1" in text and "作者: C" in text


# ---------- snapshot ----------


def _db():
    engine = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": ":memory:", "postgres_dsn": "", "mysql_dsn": ""}}
    )
    init_db(engine)
    return make_session_factory(engine)  # factory；调用方 `with _db()() as s`


def test_snapshot_text_only(tmp_path):
    with _db()() as s:
        dto = PostDTO(
            platform="pixiv",
            post_id="1",
            creator_id="42",
            title="T1",
            post_type="illust",
            page_count=1,
            tags=("a",),
            file_urls=("https://x/1.jpg",),
        )
        post, files = ingest(s, dto)
        new = PostDTO(
            platform="pixiv",
            post_id="1",
            creator_id="42",
            title="T2",
            post_type="illust",
            page_count=1,
            tags=("a", "b"),
            file_urls=("https://x/1.jpg",),
        )
        assert detect_update(post, new, files) == "text"
        assert apply_update(s, post, new, str(tmp_path)) == "text"
        assert post.title == "T2"


def test_snapshot_physical_renames_dir(tmp_path):
    with _db()() as s:
        dto = PostDTO(
            platform="pixiv",
            post_id="1",
            creator_id="42",
            title="T",
            post_type="illust",
            page_count=1,
            tags=(),
            file_urls=("https://x/1.jpg",),
            meta={"creator_name": "Alice"},
        )
        post, files = ingest(s, dto)
        from pixall.download.sidecar import creator_dir

        d = creator_dir(str(tmp_path), "42", "Alice")
        import os

        os.makedirs(d, exist_ok=True)
        open(f"{d}/x.jpg", "w").close()
        from sqlalchemy import select

        from pixall.core.ports import PostDTO as P
        from pixall.storage.orm import File

        new = P(
            platform="pixiv",
            post_id="1",
            creator_id="42",
            title="T",
            post_type="illust",
            page_count=2,
            tags=(),
            file_urls=("https://x/1_v2.jpg", "https://x/2.jpg"),
            meta={"creator_name": "Alice"},
        )
        assert detect_update(post, new, files) == "physical"
        assert apply_update(s, post, new, str(tmp_path)) == "physical"
        backups = [n for n in os.listdir(tmp_path) if "__backup_" in n]
        assert backups and any(
            "Alice (42)__backup_1_" in n for n in backups
        )  # 按 old.creator_name 定位旧目录备份
        synced = list(s.execute(select(File).where(File.post_id == post.id).order_by(File.page)).scalars())
        assert [(f.page, f.url, f.status) for f in synced] == [
            (0, "https://x/1_v2.jpg", "pending"),
            (1, "https://x/2.jpg", "pending"),
        ]


# ---------- server ----------


def test_server_rest_and_rules_flow(tmp_path):
    from fastapi.testclient import TestClient

    from pixall.accounts.vault import TokenVault
    from pixall.server.app import create_app

    cfg = {
        "storage": {
            "backend": "sqlite",
            "sqlite_path": str(tmp_path / "srv.db"),
            "postgres_dsn": "",
            "mysql_dsn": "",
        },
        "net": {
            "timeout_seconds": 30,
            "proxy_url": "",
            "pximg": {"referer": "https://www.pixiv.net/", "host": "i.pximg.net"},
        },
        "accounts": {
            "vault_key_env": "PIXALL_TOKEN_KEY",
            "private_source_types": ["account_follows"],
            "health": {
                "start_score": 100.0,
                "penalty_per_429": 15.0,
                "penalty_per_quota": 0.01,
                "min_score_route": 40.0,
            },
        },
        "server": {
            "host": "127.0.0.1",
            "port": 4001,
            "role": "standalone",
            "cors_origins": ["http://127.0.0.1:4001"],
            "api_token_env": "PIXALL_API_TOKEN",
        },
    }

    async def fake_discover(spec):
        from pixall.core.ports import PostDTO

        return [
            PostDTO(
                platform="pixiv",
                post_id="9",
                creator_id="7",
                title="Srv",
                post_type="illust",
                page_count=1,
                tags=("t",),
                file_urls=("https://x/9.jpg",),
            )
        ]

    app = create_app(cfg, vault=TokenVault("test-master-key"), discover_fn=fake_discover)
    client = TestClient(app)

    # 账号
    r = client.post("/api/v1/accounts", json={"alias": "a1", "refresh_token": "tok"})
    assert r.status_code == 200 and r.json()["token_masked"].startswith("***")
    r2 = client.post("/api/v1/accounts", json={"alias": "a1", "refresh_token": "tok"})
    assert r2.status_code == 409  # 别名冲突
    err = r2.json()
    assert set(err.keys()) >= {"code", "message", "detail", "request_id"}
    assert err["code"] == "conflict"

    # 任务（发现注入 → 入库）
    r = client.post(
        "/api/v1/jobs",
        json={"source_platform": "pixiv", "source_type": "tag_search", "source_params": {"word": "x"}},
    )
    assert r.status_code == 200 and r.json()["found"] == 1
    job_id = r.json()["id"]
    assert client.get("/api/v1/jobs").json()[0]["status"] == "done"
    assert client.post(f"/api/v1/jobs/{job_id}/retry").json()["reset"] == 0
    assert client.post(f"/api/v1/jobs/{job_id}/pardon").json()["pardoned"] == 0

    # 资料库与状态
    assert len(client.get("/api/v1/library").json()["items"]) == 1
    assert client.get("/api/v1/preference").json()["module"] == "preference"
    assert client.get("/api/v1/status").json()["jobs_total"] == 1

    # 规则导入导出与回溯
    r = client.post("/api/v1/rules/import", json={"fmt": "txt", "content": "black|tag|badtag|global|\n"})
    assert r.json()["added"] == 1
    r = client.get("/api/v1/rules/export?fmt=json")
    assert "badtag" in r.json()["content"]
    r = client.get("/api/v1/rules/formats")
    assert set(r.json()["formats"]) == {"json", "txt", "csv", "toml", "yaml", "yml"}
    assert client.post("/api/v1/rules/reevaluate").status_code == 200


def test_event_bus_buffer():
    from pixall.server.events import Event, EventBus

    bus = EventBus()
    bus.emit(Event(kind="file.downloaded", payload={"pid": "1"}))
    assert bus.recent()[0].kind == "file.downloaded"
    assert bus.recent()[0].payload == {"pid": "1"}
