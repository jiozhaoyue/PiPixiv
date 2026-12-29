"""引擎 ORM 模型（SQLAlchemy 2.0 风格，三后端方言收敛在此层）。

身份纪律：File 以 (post_id, page) 为身份单位（页级断点续传）；
DownloadHistory 以 (platform, post_id, page) 幂等（换 PID 重传拦截靠可选 file_hash）。
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Account(Base):
    """账号池（FR-A1/A2/A3）。令牌只存 sealed 形态，响应层只回显 masked。"""

    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    platform: Mapped[str] = mapped_column(String(32), default="pixiv")
    alias: Mapped[str] = mapped_column(String(128), unique=True)
    sealed_token: Mapped[str] = mapped_column(String(4096), default="")
    token_masked: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active|disabled|expired
    health_score: Mapped[float] = mapped_column(Float, default=100.0)
    quota_used: Mapped[int] = mapped_column(Integer, default=0)
    consecutive_429: Mapped[int] = mapped_column(Integer, default=0)
    last_429_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_refresh_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    token_generation: Mapped[int] = mapped_column(Integer, default=0)  # 串行刷新双检依据
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Post(Base):
    """作品（Post 轴 + Artist 轴落点）。页文件见 File。"""

    __tablename__ = "posts"
    __table_args__ = (UniqueConstraint("platform", "post_id", name="uq_post_platform_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    platform: Mapped[str] = mapped_column(String(32))
    post_id: Mapped[str] = mapped_column(String(64))
    creator_id: Mapped[str] = mapped_column(String(64), index=True)
    creator_name: Mapped[str] = mapped_column(String(256), default="")
    title: Mapped[str] = mapped_column(String(512), default="")
    post_type: Mapped[str] = mapped_column(
        String(16), default="illust"
    )  # illust|manga|ugoira|novel|audio|video|file|other
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    cloud_status: Mapped[str] = mapped_column(String(16), default="active")  # active|deleted|hidden
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class File(Base):
    """页文件：页级状态机 pending→downloading→downloaded/failed→dead（FR-D1/D4）。"""

    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("post_id", "page", name="uq_file_post_page"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id"), index=True)
    page: Mapped[int] = mapped_column(Integer, default=0)
    url: Mapped[str] = mapped_column(String(1024), default="")
    local_path: Mapped[str] = mapped_column(String(1024), default="")
    status: Mapped[str] = mapped_column(
        String(16), default="pending"
    )  # pending|downloading|downloaded|failed|dead
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(String(1024), default="")
    content_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DownloadHistory(Base):
    """下载历史幂等表（FR-D6）：重复发现不重复下载。"""

    __tablename__ = "download_history"
    __table_args__ = (UniqueConstraint("platform", "post_id", "page", name="uq_dlhist"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    platform: Mapped[str] = mapped_column(String(32))
    post_id: Mapped[str] = mapped_column(String(64))
    page: Mapped[int] = mapped_column(Integer, default=0)
    url: Mapped[str] = mapped_column(String(1024), default="")
    file_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)  # 可选哈希层
    downloaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    """任务表（FR-S7）：来源显式声明，禁止隐式默认。"""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    job_type: Mapped[str] = mapped_column(String(32))  # discover|fetch_creator|fetch_thumbs|upgrade_original
    source_platform: Mapped[str] = mapped_column(String(32))
    source_type: Mapped[str] = mapped_column(String(64))
    source_params: Mapped[dict] = mapped_column(JSON, default=dict)
    account_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("accounts.id"), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), default="pending"
    )  # pending|running|paused|done|failed|canceled
    error: Mapped[str] = mapped_column(String(1024), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Rule(Base):
    """机械黑/白名单规则（FR-R1/R2）：作用域 + 立即否决语义的数据落点。"""

    __tablename__ = "rules"
    __table_args__ = (
        UniqueConstraint("mode", "rule_type", "rule_value", "scope", "scope_ref", name="uq_rule"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    mode: Mapped[str] = mapped_column(String(8))  # black|white
    rule_type: Mapped[str] = mapped_column(String(16))  # tag|creator|keyword
    rule_value: Mapped[str] = mapped_column(String(256))
    scope: Mapped[str] = mapped_column(String(16), default="global")  # global|account|target
    scope_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
