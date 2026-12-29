"""存储层测试：三后端工厂（sqlite 实测 + 其余 URL 组装）与模型唯一约束。"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from pixall.storage.engine import build_engine, init_db, make_session_factory
from pixall.storage.orm import Account, DownloadHistory, File, Job, Post, Rule

CFG_SQLITE = {
    "storage": {"backend": "sqlite", "sqlite_path": ":memory:", "postgres_dsn": "", "mysql_dsn": ""}
}


def test_engine_sqlite_and_init():
    engine = build_engine(CFG_SQLITE)
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        acc = Account(alias="a1", sealed_token="v1:x", token_masked="***x")
        s.add(acc)
        s.commit()
        got = s.execute(select(Account).where(Account.alias == "a1")).scalar_one()
        assert got.health_score == 100.0


@pytest.mark.parametrize(
    "backend,dsn",
    [
        ("postgresql", "postgresql+psycopg://u:p@h/db"),
        ("mysql", "mysql+pymysql://u:p@h/db"),
    ],
)
def test_engine_urls(backend, dsn):
    cfg = {"storage": {"backend": backend, "sqlite_path": "", "postgres_dsn": dsn, "mysql_dsn": dsn}}
    if backend == "postgresql":
        pytest.importorskip("psycopg")
    else:
        pytest.importorskip("pymysql")
    engine = build_engine(cfg)
    assert engine.url.drivername.startswith(backend)


def test_unknown_backend_raises():
    with pytest.raises(ValueError):
        build_engine(
            {"storage": {"backend": "oracle", "sqlite_path": "", "postgres_dsn": "", "mysql_dsn": ""}}
        )


def test_post_file_unique_constraints():
    engine = build_engine(CFG_SQLITE)
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        p = Post(platform="pixiv", post_id="123", creator_id="9")
        s.add(p)
        s.commit()
        s.add(File(post_id=p.id, page=0, url="u"))
        s.commit()
        # 同 (platform, post_id) 重复 → 拒绝
        s.add(Post(platform="pixiv", post_id="123", creator_id="9"))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
        # 同 (post_id, page) 重复 → 拒绝
        s.add(File(post_id=p.id, page=0, url="u2"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_download_history_idempotent():
    engine = build_engine(CFG_SQLITE)
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        s.add(DownloadHistory(platform="pixiv", post_id="1", page=0, url="u"))
        s.commit()
        s.add(DownloadHistory(platform="pixiv", post_id="1", page=0, url="u"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_job_and_rule_tables():
    engine = build_engine(CFG_SQLITE)
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        s.add(
            Job(
                job_type="discover",
                source_platform="pixiv",
                source_type="tag_search",
                source_params={"tag": "R-18G"},
            )
        )
        s.add(Rule(mode="black", rule_type="tag", rule_value="グロ"))
        s.commit()
        assert s.execute(select(Job)).scalar_one().source_params == {"tag": "R-18G"}
