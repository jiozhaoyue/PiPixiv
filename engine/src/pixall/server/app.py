"""FastAPI 应用工厂：双轨 API（/upstream/pixiv/* + /pximg/* 与版本化 /api/v1/* + WS）。

安全与工程强约束：
- Fail-Closed 凭据保险库校验（缺失密钥与可用系统 keyring 时拒绝启动）；
- 统一错误体：{"code": str, "message": str, "detail": Any, "request_id": str}；
- CORS 仅允许显式白名单，严禁 "*"；
- 监听非回环地址或 server 角色时强制启用 Bearer API Token 鉴权；
- 所有数据库会话通过上下文管理器显式关闭。
"""

from __future__ import annotations

import asyncio
import hmac
import importlib.util
import os
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError

from pixall import __version__
from pixall.accounts.pool import AccountPool
from pixall.accounts.vault import TokenVault, vault_from_config
from pixall.core.ports import SourceSpec
from pixall.download.ingestion import ingest
from pixall.download.jobs import JobRunner
from pixall.rules import io as rules_io
from pixall.rules.retroactive import reevaluate_pending
from pixall.server.events import Event, EventBus
from pixall.server.upstream import build_upstream_router
from pixall.storage.engine import build_engine, init_db, make_session_factory
from pixall.storage.orm import Account, File, Job, Post, Rule, utcnow

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_HTTP_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    502: "upstream_error",
}


class ErrorResponse(BaseModel):
    code: str
    message: str
    detail: Any = None
    request_id: str


class AccountIn(BaseModel):
    alias: str
    refresh_token: str
    platform: str = "pixiv"


class AccountOut(BaseModel):
    id: str
    platform: str
    alias: str
    status: str
    token_masked: str
    health_score: float


class AccountDeleteOut(BaseModel):
    deleted: bool
    id: str


class JobIn(BaseModel):
    source_platform: str
    source_type: str
    source_params: dict[str, Any] = Field(default_factory=dict)
    account_id: str | None = None
    job_type: str = "discover"


class JobOut(BaseModel):
    id: str
    type: str
    source_platform: str
    source_type: str
    status: str
    error: str
    account_id: str | None = None


class JobDetailOut(JobOut):
    source_params: dict[str, Any] = Field(default_factory=dict)


class JobCreateOut(BaseModel):
    id: str
    status: str
    found: int | None = None
    queued: int | None = None
    vetoed: int | None = None


class JobStatusOut(BaseModel):
    id: str
    status: str


class JobRetryOut(BaseModel):
    id: str
    reset: int


class JobPardonOut(BaseModel):
    id: str
    pardoned: int


class RuleIn(BaseModel):
    mode: Literal["black", "white"] = "black"
    rule_type: Literal["tag", "creator", "keyword"]
    rule_value: str = Field(min_length=1, max_length=256)
    scope: Literal["global", "account", "target"] = "global"
    scope_ref: str | None = Field(default=None, max_length=64)


class RuleOut(BaseModel):
    id: str
    mode: str
    rule_type: str
    rule_value: str
    scope: str
    scope_ref: str | None = None


class RuleDeleteOut(BaseModel):
    deleted: bool
    id: str


class RulesImportIn(BaseModel):
    fmt: str
    content: str
    mode: str = "black"


class RulesImportOut(BaseModel):
    added: int
    skipped: int


class RulesExportOut(BaseModel):
    fmt: str
    content: str


class RulesFormatsOut(BaseModel):
    formats: list[str]


class RulesReevaluateOut(BaseModel):
    vetoed_post_ids: list[str]
    count: int


class LibraryFileOut(BaseModel):
    id: str
    page: int
    status: str
    retry_count: int
    last_error: str
    local_path: str


class LibraryItemOut(BaseModel):
    platform: str
    post_id: str
    creator_id: str
    creator_name: str
    title: str
    post_type: str
    cloud_status: str
    tags: list[str]
    files: list[LibraryFileOut]


class LibraryListOut(BaseModel):
    items: list[LibraryItemOut]
    total: int
    offset: int
    limit: int


class PreferenceStatusOut(BaseModel):
    enabled: bool
    module: str


class StatusOut(BaseModel):
    version: str
    accounts_total: int
    jobs_total: int
    files: dict[str, int]
    events_recent: int


class EventOut(BaseModel):
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)
    at: str


class EventsOut(BaseModel):
    items: list[EventOut]


class PardonIn(BaseModel):
    file_ids: list[str] | None = None


class RetryIn(BaseModel):
    post_ids: list[str] | None = None


_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


def _error_payload(code: str, message: str, detail: Any, request_id: str) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail, "request_id": request_id}


def _request_id_of(request: Request) -> str:
    return getattr(request.state, "request_id", "") or request.headers.get("X-Request-ID") or uuid.uuid4().hex


def _resolve_api_token(cfg: dict) -> tuple[bool, str]:
    srv = cfg.get("server") or {}
    host = str(srv.get("host", "127.0.0.1")).strip().lower()
    role = str(srv.get("role", "standalone")).strip().lower()
    auth_required = role == "server" or host not in _LOOPBACK_HOSTS
    token_env = srv.get("api_token_env", "PIXALL_API_TOKEN")
    token = str(srv.get("api_token") or os.environ.get(token_env, "")).strip()
    if auth_required and not token:
        raise ValueError(f"API bearer token required for host={host!r} role={role!r}: set {token_env}")
    return auth_required, token


def _extract_bearer(header_val: str | None) -> str:
    if not header_val:
        return ""
    parts = header_val.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


def _validate_cors(cfg: dict) -> list[str]:
    origins = list((cfg.get("server") or {}).get("cors_origins") or [])
    if any(o.strip() == "*" for o in origins):
        raise ValueError("wildcard CORS origin '*' is forbidden; configure explicit allowlist")
    return origins


def _engine_of(cfg: dict):
    eng = build_engine(cfg)
    init_db(eng)
    return eng


def _build_app(
    cfg: dict,
    *,
    resolved_vault: TokenVault | None,
    cors_origins: list[str],
    auth_required: bool,
    api_token: str,
    engine: Any,
    session_factory: Any,
    event_bus: EventBus,
    upstream_router: Any,
    upstream_state: Any,
    discover_fn=None,
    runner: JobRunner | None = None,
    archive_dir: str = ".",
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            if upstream_state is not None:
                await upstream_state.close()
            if engine is not None:
                engine.dispose()

    app = FastAPI(title="PixAll", version=__version__, lifespan=lifespan)
    app.state.cfg = cfg
    app.state.bus = event_bus
    app.state.vault = resolved_vault
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.discover_fn = discover_fn
    app.state.runner = runner or (
        JobRunner(cfg, session_factory, event_bus, archive_dir=archive_dir)
        if session_factory is not None
        else None
    )
    app.state.upstream = upstream_state
    app.state.bg_tasks = set()

    # ---- 中间件：request_id + 远程 Bearer 鉴权 ----

    @app.middleware("http")
    async def request_context_and_auth(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = rid
        if auth_required and request.method != "OPTIONS":
            provided = _extract_bearer(request.headers.get("Authorization"))
            if not provided or not hmac.compare_digest(provided, api_token):
                resp = JSONResponse(
                    status_code=401,
                    content=_error_payload("unauthorized", "valid bearer token required", None, rid),
                )
                resp.headers["X-Request-ID"] = rid
                return resp
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    # ---- 全局统一错误体 ----

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException):
        rid = _request_id_of(request)
        code = _HTTP_ERROR_CODES.get(exc.status_code, f"http_{exc.status_code}")
        msg = exc.detail if isinstance(exc.detail, str) else "request failed"
        detail = None if isinstance(exc.detail, str) else exc.detail
        resp = JSONResponse(status_code=exc.status_code, content=_error_payload(code, msg, detail, rid))
        resp.headers["X-Request-ID"] = rid
        return resp

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        rid = _request_id_of(request)
        resp = JSONResponse(
            status_code=422,
            content=_error_payload("validation_error", "invalid request payload", exc.errors(), rid),
        )
        resp.headers["X-Request-ID"] = rid
        return resp

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception):
        rid = _request_id_of(request)
        resp = JSONResponse(
            status_code=500,
            content=_error_payload("internal_error", "internal server error", None, rid),
        )
        resp.headers["X-Request-ID"] = rid
        return resp

    # ---- 账号 (/api/v1/accounts) ----

    @app.post("/api/v1/accounts", response_model=AccountOut, responses=_ERROR_RESPONSES)
    def add_account(body: AccountIn) -> AccountOut:
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            try:
                view = pool.register(body.alias, body.refresh_token, platform=body.platform)
            except ValueError as e:
                raise HTTPException(409, str(e)) from e
        app.state.bus.emit(
            Event(kind="account.added", payload={"alias": body.alias, "platform": body.platform})
        )
        return AccountOut(
            id=view.id,
            platform=view.platform,
            alias=view.alias,
            status=view.status,
            token_masked=view.token_masked,
            health_score=view.health_score,
        )

    @app.get("/api/v1/accounts", response_model=list[AccountOut], responses=_ERROR_RESPONSES)
    def list_accounts() -> list[AccountOut]:
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            return [AccountOut(**v.__dict__) for v in pool.list_accounts()]

    @app.delete("/api/v1/accounts/{account_id}", response_model=AccountDeleteOut, responses=_ERROR_RESPONSES)
    def delete_account(account_id: str) -> AccountDeleteOut:
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            try:
                pool.delete_account(account_id)
            except KeyError as e:
                raise HTTPException(404, str(e)) from e
        app.state.bus.emit(Event(kind="account.deleted", payload={"id": account_id}))
        return AccountDeleteOut(deleted=True, id=account_id)

    # ---- 任务 (/api/v1/jobs) ----

    @app.post("/api/v1/jobs", response_model=JobCreateOut, responses=_ERROR_RESPONSES)
    async def create_job(body: JobIn) -> JobCreateOut:
        spec = SourceSpec(
            platform=body.source_platform,
            source_type=body.source_type,
            params=body.source_params,
        )
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            account_id = body.account_id
            if account_id is None and session.execute(select(func.count(Account.id))).scalar():
                try:
                    account_id = pool.route_for_source(body.source_type).id
                except ValueError as e:
                    raise HTTPException(422, str(e)) from e
            job = Job(
                job_type=body.job_type,
                source_platform=spec.platform,
                source_type=spec.source_type,
                source_params=dict(spec.params),
                account_id=account_id,
                status="pending",
            )
            session.add(job)
            session.commit()
            job_id = job.id
            rules = rules_io.all_rules_from_db(session)
            app.state.bus.emit(
                Event(
                    kind="job.created",
                    payload={"id": job_id, "platform": spec.platform, "source_type": spec.source_type},
                )
            )

            if app.state.discover_fn:
                dtos = await app.state.discover_fn(spec)
                queued = vetoed = 0
                for dto in dtos:
                    post, files = ingest(session, dto, rules=rules, context_account_id=account_id)
                    if post is None:
                        vetoed += 1
                    else:
                        queued += len(files)
                job.status = "done"
                job.finished_at = job.started_at = utcnow()
                session.commit()
                app.state.bus.emit(
                    Event(
                        kind="job.done",
                        payload={"id": job_id, "found": len(dtos), "queued": queued, "vetoed": vetoed},
                    )
                )
                return JobCreateOut(id=job_id, status="done", found=len(dtos), queued=queued, vetoed=vetoed)

        task = asyncio.create_task(app.state.runner.run(job_id))
        app.state.bg_tasks.add(task)
        task.add_done_callback(app.state.bg_tasks.discard)
        return JobCreateOut(id=job_id, status="pending")

    @app.get("/api/v1/jobs", response_model=list[JobOut], responses=_ERROR_RESPONSES)
    def list_jobs() -> list[JobOut]:
        with app.state.session_factory() as session:
            rows = session.execute(select(Job).order_by(Job.created_at.desc())).scalars().all()
            return [
                JobOut(
                    id=j.id,
                    type=j.job_type,
                    source_platform=j.source_platform,
                    source_type=j.source_type,
                    status=j.status,
                    error=j.error,
                    account_id=j.account_id,
                )
                for j in rows
            ]

    @app.get("/api/v1/jobs/{job_id}", response_model=JobDetailOut, responses=_ERROR_RESPONSES)
    def get_job(job_id: str) -> JobDetailOut:
        with app.state.session_factory() as session:
            j = session.get(Job, job_id)
            if j is None:
                raise HTTPException(404, f"job not found: {job_id}")
            return JobDetailOut(
                id=j.id,
                type=j.job_type,
                source_platform=j.source_platform,
                source_type=j.source_type,
                source_params=j.source_params or {},
                status=j.status,
                error=j.error,
                account_id=j.account_id,
            )

    @app.post("/api/v1/jobs/{job_id}/pause", response_model=JobStatusOut, responses=_ERROR_RESPONSES)
    def pause_job(job_id: str) -> JobStatusOut:
        if not app.state.runner.pause(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return JobStatusOut(id=job_id, status="paused")

    @app.post("/api/v1/jobs/{job_id}/resume", response_model=JobStatusOut, responses=_ERROR_RESPONSES)
    def resume_job(job_id: str) -> JobStatusOut:
        if not app.state.runner.resume(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return JobStatusOut(id=job_id, status="running")

    @app.post("/api/v1/jobs/{job_id}/cancel", response_model=JobStatusOut, responses=_ERROR_RESPONSES)
    def cancel_job(job_id: str) -> JobStatusOut:
        if not app.state.runner.cancel(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return JobStatusOut(id=job_id, status="canceled")

    @app.post("/api/v1/jobs/{job_id}/retry", response_model=JobRetryOut, responses=_ERROR_RESPONSES)
    def retry_job(job_id: str, body: RetryIn | None = None) -> JobRetryOut:
        with app.state.session_factory() as session:
            if session.get(Job, job_id) is None:
                raise HTTPException(404, f"job not found: {job_id}")
        reset_count = app.state.runner.retry_failed(post_ids=body.post_ids if body else None)
        app.state.bus.emit(Event(kind="job.retried", payload={"id": job_id, "reset": reset_count}))
        return JobRetryOut(id=job_id, reset=reset_count)

    @app.post("/api/v1/jobs/{job_id}/pardon", response_model=JobPardonOut, responses=_ERROR_RESPONSES)
    def pardon_job(job_id: str, body: PardonIn | None = None) -> JobPardonOut:
        with app.state.session_factory() as session:
            if session.get(Job, job_id) is None:
                raise HTTPException(404, f"job not found: {job_id}")
        pardoned = app.state.runner.pardon_dead(file_ids=body.file_ids if body else None)
        app.state.bus.emit(Event(kind="job.pardoned", payload={"id": job_id, "pardoned": pardoned}))
        return JobPardonOut(id=job_id, pardoned=pardoned)

    # ---- 规则 (/api/v1/rules) ----

    @app.get("/api/v1/rules", response_model=list[RuleOut], responses=_ERROR_RESPONSES)
    def list_rules(
        mode: str | None = Query(default=None),
        scope: str | None = Query(default=None),
    ) -> list[RuleOut]:
        with app.state.session_factory() as session:
            stmt = select(Rule).order_by(Rule.created_at.desc())
            if mode:
                stmt = stmt.where(Rule.mode == mode)
            if scope:
                stmt = stmt.where(Rule.scope == scope)
            rows = session.execute(stmt).scalars().all()
            return [
                RuleOut(
                    id=r.id,
                    mode=r.mode,
                    rule_type=r.rule_type,
                    rule_value=r.rule_value,
                    scope=r.scope,
                    scope_ref=r.scope_ref,
                )
                for r in rows
            ]

    @app.post("/api/v1/rules", response_model=RuleOut, responses=_ERROR_RESPONSES)
    def add_rule(body: RuleIn) -> RuleOut:
        rule_value = body.rule_value.strip()
        if not rule_value:
            raise HTTPException(400, "rule_value must not be empty")
        scope_ref = body.scope_ref.strip() if body.scope_ref else None
        with app.state.session_factory() as session:
            dup = session.execute(
                select(Rule).where(
                    Rule.mode == body.mode,
                    Rule.rule_type == body.rule_type,
                    Rule.rule_value == rule_value,
                    Rule.scope == body.scope,
                    Rule.scope_ref == scope_ref,
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise HTTPException(409, "rule already exists")
            rule = Rule(
                mode=body.mode,
                rule_type=body.rule_type,
                rule_value=rule_value,
                scope=body.scope,
                scope_ref=scope_ref,
            )
            session.add(rule)
            try:
                session.commit()
            except IntegrityError as e:
                session.rollback()
                raise HTTPException(409, "rule already exists") from e
            out = RuleOut(
                id=rule.id,
                mode=rule.mode,
                rule_type=rule.rule_type,
                rule_value=rule.rule_value,
                scope=rule.scope,
                scope_ref=rule.scope_ref,
            )
        app.state.bus.emit(Event(kind="rules.added", payload={"id": out.id, "rule_type": out.rule_type}))
        return out

    @app.delete("/api/v1/rules/{rule_id}", response_model=RuleDeleteOut, responses=_ERROR_RESPONSES)
    def delete_rule(rule_id: str) -> RuleDeleteOut:
        with app.state.session_factory() as session:
            rule = session.get(Rule, rule_id)
            if rule is None:
                raise HTTPException(404, f"rule not found: {rule_id}")
            session.delete(rule)
            session.commit()
        app.state.bus.emit(Event(kind="rules.deleted", payload={"id": rule_id}))
        return RuleDeleteOut(deleted=True, id=rule_id)

    @app.post("/api/v1/rules/import", response_model=RulesImportOut, responses=_ERROR_RESPONSES)
    def rules_import(body: RulesImportIn) -> RulesImportOut:
        try:
            specs = rules_io.import_rules(body.content, body.fmt)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        with app.state.session_factory() as session:
            added, skipped = rules_io.import_upsert(session, specs)
        app.state.bus.emit(Event(kind="rules.imported", payload={"added": added, "skipped": skipped}))
        return RulesImportOut(added=added, skipped=skipped)

    @app.get("/api/v1/rules/export", response_model=RulesExportOut, responses=_ERROR_RESPONSES)
    def rules_export(fmt: str = "json") -> RulesExportOut:
        with app.state.session_factory() as session:
            specs = rules_io.all_rules_from_db(session)
            try:
                content = rules_io.export_rules(specs, fmt)
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            return RulesExportOut(fmt=fmt, content=content)

    @app.get("/api/v1/rules/formats", response_model=RulesFormatsOut, responses=_ERROR_RESPONSES)
    def rules_formats() -> RulesFormatsOut:
        return RulesFormatsOut(formats=rules_io.known_formats())

    @app.post("/api/v1/rules/reevaluate", response_model=RulesReevaluateOut, responses=_ERROR_RESPONSES)
    def rules_reevaluate() -> RulesReevaluateOut:
        with app.state.session_factory() as session:
            specs = rules_io.all_rules_from_db(session)
            vetoed = reevaluate_pending(session, specs)
        app.state.bus.emit(Event(kind="rules.reevaluated", payload={"vetoed": len(vetoed)}))
        return RulesReevaluateOut(vetoed_post_ids=vetoed, count=len(vetoed))

    # ---- 资料库与偏好模块 (/api/v1/library, /api/v1/preference) ----

    @app.get("/api/v1/library", response_model=LibraryListOut, responses=_ERROR_RESPONSES)
    def library_list(
        cloud_status: str | None = Query(default=None),
        file_status: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> LibraryListOut:
        with app.state.session_factory() as session:
            filters = []
            if cloud_status:
                filters.append(Post.cloud_status == cloud_status)
            if file_status:
                filters.append(exists(select(1).where(File.post_id == Post.id, File.status == file_status)))
            count_stmt = select(func.count(Post.id))
            stmt = select(Post)
            if filters:
                count_stmt = count_stmt.where(*filters)
                stmt = stmt.where(*filters)
            total = int(session.execute(count_stmt).scalar() or 0)
            posts = (
                session.execute(
                    stmt.order_by(Post.updated_at.desc(), Post.id.desc()).offset(offset).limit(limit)
                )
                .scalars()
                .all()
            )
            files_by_post: dict[str, list[File]] = defaultdict(list)
            if posts:
                post_ids = [p.id for p in posts]
                f_stmt = select(File).where(File.post_id.in_(post_ids))
                if file_status:
                    f_stmt = f_stmt.where(File.status == file_status)
                for f in session.execute(f_stmt).scalars().all():
                    files_by_post[f.post_id].append(f)
            items = [
                LibraryItemOut(
                    platform=p.platform,
                    post_id=p.post_id,
                    creator_id=p.creator_id,
                    creator_name=p.creator_name,
                    title=p.title,
                    post_type=p.post_type,
                    cloud_status=p.cloud_status,
                    tags=[str(t) for t in (p.tags or [])],
                    files=[
                        LibraryFileOut(
                            id=f.id,
                            page=f.page,
                            status=f.status,
                            retry_count=f.retry_count,
                            last_error=f.last_error,
                            local_path=f.local_path,
                        )
                        for f in sorted(files_by_post.get(p.id, ()), key=lambda x: x.page)
                    ],
                )
                for p in posts
            ]
            return LibraryListOut(items=items, total=total, offset=offset, limit=limit)

    @app.get("/api/v1/preference", response_model=PreferenceStatusOut, responses=_ERROR_RESPONSES)
    def preference_status() -> PreferenceStatusOut:
        enabled = importlib.util.find_spec("onnxruntime") is not None
        return PreferenceStatusOut(enabled=enabled, module="preference")

    # ---- 状态与事件 (/api/v1/status, /api/v1/events) ----

    @app.get("/api/v1/status", response_model=StatusOut, responses=_ERROR_RESPONSES)
    def status() -> StatusOut:
        with app.state.session_factory() as session:
            jobs_total = session.execute(select(func.count(Job.id))).scalar() or 0
            accounts_total = session.execute(select(func.count(Account.id))).scalar() or 0
            file_rows = session.execute(select(File.status, func.count(File.id)).group_by(File.status)).all()
            file_counts = {str(st): int(cnt) for st, cnt in file_rows}
        return StatusOut(
            version=__version__,
            accounts_total=int(accounts_total),
            jobs_total=int(jobs_total),
            files=file_counts,
            events_recent=len(app.state.bus.recent()),
        )

    @app.get("/api/v1/events", response_model=EventsOut, responses=_ERROR_RESPONSES)
    def list_events(limit: int = Query(default=50, ge=1, le=500)) -> EventsOut:
        events = app.state.bus.recent(limit)
        return EventsOut(items=[EventOut(kind=e.kind, payload=e.payload, at=e.at) for e in events])

    # ---- WS (/api/v1/ws/events) ----

    @app.websocket("/api/v1/ws/events")
    async def ws_events(ws: WebSocket):
        if auth_required:
            token = ws.query_params.get("token") or _extract_bearer(ws.headers.get("authorization"))
            if not token or not hmac.compare_digest(token, api_token):
                await ws.close(code=1008)
                return
        await ws.accept()
        q = await app.state.bus.subscribe()
        try:
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15)
                    await ws.send_json({"kind": event.kind, "payload": event.payload, "at": event.at})
                except TimeoutError:
                    await ws.send_json({"kind": "ping"})
        except WebSocketDisconnect:
            pass
        finally:
            app.state.bus.unsubscribe(q)

    # ---- 上游官方透传 + pximg 反代 ----

    app.include_router(upstream_router)

    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    return app


def create_app(
    cfg: dict,
    *,
    bus: EventBus | None = None,
    vault: TokenVault | None = None,
    discover_fn=None,
    runner: JobRunner | None = None,
    archive_dir: str = ".",
) -> FastAPI:
    """应用工厂：Fail-Closed 校验保险库、CORS 与远程鉴权，挂载 /api/v1/* 与 /upstream/*。"""
    resolved_vault = vault or vault_from_config(cfg)
    resolved_vault.ensure_ready()
    cors_origins = _validate_cors(cfg)
    auth_required, api_token = _resolve_api_token(cfg)

    engine = _engine_of(cfg)
    session_factory = make_session_factory(engine)
    event_bus = bus or EventBus()
    upstream_router, upstream_state = build_upstream_router(cfg, session_factory)
    return _build_app(
        cfg,
        resolved_vault=resolved_vault,
        cors_origins=cors_origins,
        auth_required=auth_required,
        api_token=api_token,
        engine=engine,
        session_factory=session_factory,
        event_bus=event_bus,
        upstream_router=upstream_router,
        upstream_state=upstream_state,
        discover_fn=discover_fn,
        runner=runner,
        archive_dir=archive_dir,
    )


def build_openapi_schema(cfg: dict) -> dict[str, Any]:
    """零 IO、零凭据静态导出 OpenAPI schema，不影响 create_app 的 Fail-Closed 校验。"""
    upstream_router, upstream_state = build_upstream_router(cfg, None)
    app = _build_app(
        cfg,
        resolved_vault=None,
        cors_origins=[],
        auth_required=False,
        api_token="",
        engine=None,
        session_factory=None,
        event_bus=EventBus(),
        upstream_router=upstream_router,
        upstream_state=upstream_state,
    )
    return app.openapi()
