"""存储后端工厂（FR-C5）：三后端 URL 组装、Alembic 迁移与会话工厂。方言差异全部收敛于此。"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

_MIGRATIONS_DIR = Path(__file__).with_name("migrations")


def _sqlite_url(cfg: dict) -> str:
    raw = str(cfg["storage"]["sqlite_path"])
    if raw == ":memory:":
        return "sqlite+pysqlite:///:memory:"
    path = Path(raw)
    return f"sqlite+pysqlite:///{path.as_posix()}"


def build_engine(cfg: dict, *, echo: bool = False) -> Engine:
    """按配置 [storage].backend 创建 Engine。驱动缺失时报可读错误。"""
    backend = cfg["storage"]["backend"]
    if backend == "sqlite":
        url = _sqlite_url(cfg)
    elif backend == "postgresql":
        url = cfg["storage"]["postgres_dsn"]
    elif backend == "mysql":
        url = cfg["storage"]["mysql_dsn"]
    else:
        raise ValueError(f"unknown storage backend: {backend}")
    kwargs: dict = {"echo": echo, "future": True}
    if backend == "sqlite":
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 5.0}
    eng = create_engine(url, **kwargs)
    if backend == "sqlite":
        is_memory = str(cfg["storage"]["sqlite_path"]) == ":memory:"

        @event.listens_for(eng, "connect")
        def _configure_sqlite(dbapi_conn, _conn_record) -> None:
            cursor = dbapi_conn.cursor()
            try:
                cursor.execute("PRAGMA busy_timeout=5000")
                cursor.execute("PRAGMA foreign_keys=ON")
                if not is_memory:
                    cursor.execute("PRAGMA journal_mode=WAL")
            finally:
                cursor.close()

    return eng


def make_alembic_config(engine: Engine) -> AlembicConfig:
    """构造指向包内迁移目录的 AlembicConfig。"""
    alembic_cfg = AlembicConfig()
    alembic_cfg.set_main_option("script_location", str(_MIGRATIONS_DIR))
    url = engine.url.render_as_string(hide_password=False).replace("%", "%%")
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    alembic_cfg.attributes["skip_logging_config"] = True
    return alembic_cfg


def upgrade_db(engine: Engine, revision: str = "head") -> None:
    """执行 Alembic 升级迁移（兼容 SQLite 内存库）。"""
    alembic_cfg = make_alembic_config(engine)
    with engine.begin() as conn:
        alembic_cfg.attributes["connection"] = conn
        command.upgrade(alembic_cfg, revision)


def downgrade_db(engine: Engine, revision: str = "base") -> None:
    """执行 Alembic 回滚迁移（用于迁移往返验收）。"""
    alembic_cfg = make_alembic_config(engine)
    with engine.begin() as conn:
        alembic_cfg.attributes["connection"] = conn
        command.downgrade(alembic_cfg, revision)


def current_revision(engine: Engine) -> str | None:
    """读取当前数据库的 Alembic revision。"""
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def init_db(engine: Engine) -> None:
    """统一通过 Alembic 迁移至 head。"""
    upgrade_db(engine, "head")


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)
