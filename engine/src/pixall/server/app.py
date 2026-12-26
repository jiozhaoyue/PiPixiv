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
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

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
from pixall.storage.orm import Account, File, Job, Post, utcnow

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


class AccountIn(BaseModel):
    alias: str
    refresh_token: str
    platform: str = "pixiv"


class JobIn(BaseModel):
    source_platform: str
    source_type: str
    source_params: dict[str, Any] = Field(default_factory=dict)
    account_id: str | None = None
    job_type: str = "discover"


class RulesImportIn(BaseModel):
    fmt: str
    content: str
    mode: str = "black"


class PardonIn(BaseModel):
    file_ids: list[str] | None = None


class RetryIn(BaseModel):
    post_ids: list[str] | None = None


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
        raise ValueError(
            f"API bearer token required for host={host!r} role={role!r}: set {token_env}"
        )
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

    @app.post("/api/v1/accounts")
    def add_account(body: AccountIn):
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            try:
                view = pool.register(body.alias, body.refresh_token, platform=body.platform)
            except ValueError as e:
                raise HTTPException(409, str(e)) from e
        app.state.bus.emit(Event(kind="account.added", payload={"alias": body.alias, "platform": body.platform}))
        return {
            "id": view.id,
            "platform": view.platform,
            "alias": view.alias,
            "status": view.status,
            "token_masked": view.token_masked,
            "health_score": view.health_score,
        }

    @app.get("/api/v1/accounts")
    def list_accounts():
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            return [v.__dict__ for v in pool.list_accounts()]

    @app.delete("/api/v1/accounts/{account_id}")
    def delete_account(account_id: str):
        with app.state.session_factory() as session:
            pool = AccountPool(session, app.state.vault, cfg)
            try:
                pool.delete_account(account_id)
            except KeyError as e:
                raise HTTPException(404, str(e)) from e
        app.state.bus.emit(Event(kind="account.deleted", payload={"id": account_id}))
        return {"deleted": True, "id": account_id}

    # ---- 任务 (/api/v1/jobs) ----

    @app.post("/api/v1/jobs")
    async def create_job(body: JobIn):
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
                Event(kind="job.created", payload={"id": job_id, "platform": spec.platform, "source_type": spec.source_type})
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
                    Event(kind="job.done", payload={"id": job_id, "found": len(dtos), "queued": queued, "vetoed": vetoed})
                )
                return {"id": job_id, "found": len(dtos), "queued": queued, "vetoed": vetoed}

        task = asyncio.create_task(app.state.runner.run(job_id))
        app.state.bg_tasks.add(task)
        task.add_done_callback(app.state.bg_tasks.discard)
        return {"id": job_id, "status": "pending"}

    @app.get("/api/v1/jobs")
    def list_jobs():
        with app.state.session_factory() as session:
            rows = session.execute(select(Job).order_by(Job.created_at.desc())).scalars().all()
            return [
                {
                    "id": j.id,
                    "type": j.job_type,
                    "source_platform": j.source_platform,
                    "source_type": j.source_type,
                    "status": j.status,
                    "error": j.error,
                    "account_id": j.account_id,
                }
                for j in rows
            ]

    @app.get("/api/v1/jobs/{job_id}")
    def get_job(job_id: str):
        with app.state.session_factory() as session:
            j = session.get(Job, job_id)
            if j is None:
                raise HTTPException(404, f"job not found: {job_id}")
            return {
                "id": j.id,
                "type": j.job_type,
                "source_platform": j.source_platform,
                "source_type": j.source_type,
                "source_params": j.source_params,
                "status": j.status,
                "error": j.error,
                "account_id": j.account_id,
            }

    @app.post("/api/v1/jobs/{job_id}/pause")
    def pause_job(job_id: str):
        if not app.state.runner.pause(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return {"id": job_id, "status": "paused"}

    @app.post("/api/v1/jobs/{job_id}/resume")
    def resume_job(job_id: str):
        if not app.state.runner.resume(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return {"id": job_id, "status": "running"}

    @app.post("/api/v1/jobs/{job_id}/cancel")
    def cancel_job(job_id: str):
        if not app.state.runner.cancel(job_id):
            raise HTTPException(404, f"job not found: {job_id}")
        return {"id": job_id, "status": "canceled"}

    @app.post("/api/v1/jobs/{job_id}/retry")
    def retry_job(job_id: str, body: RetryIn | None = None):
        with app.state.session_factory() as session:
            if session.get(Job, job_id) is None:
                raise HTTPException(404, f"job not found: {job_id}")
        reset_count = app.state.runner.retry_failed(post_ids=body.post_ids if body else None)
        app.state.bus.emit(Event(kind="job.retried", payload={"id": job_id, "reset": reset_count}))
        return {"id": job_id, "reset": reset_count}

    @app.post("/api/v1/jobs/{job_id}/pardon")
    def pardon_job(job_id: str, body: PardonIn | None = None):
        with app.state.session_factory() as session:
            if session.get(Job, job_id) is None:
                raise HTTPException(404, f"job not found: {job_id}")
        pardoned = app.state.runner.pardon_dead(file_ids=body.file_ids if body else None)
        app.state.bus.emit(Event(kind="job.pardoned", payload={"id": job_id, "pardoned": pardoned}))
        return {"id": job_id, "pardoned": pardoned}

    # ---- 规则 (/api/v1/rules) ----

    @app.post("/api/v1/rules/import")
    def rules_import(body: RulesImportIn):
        with app.state.session_factory() as session:
            specs = rules_io.import_rules(body.content, body.fmt)
            added, skipped = rules_io.import_upsert(session, specs)
        app.state.bus.emit(Event(kind="rules.imported", payload={"added": added, "skipped": skipped}))
        return {"added": added, "skipped": skipped}

    @app.get("/api/v1/rules/export")
    def rules_export(fmt: str = "json"):
        with app.state.session_factory() as session:
            specs = rules_io.all_rules_from_db(session)
            return {"fmt": fmt, "content": rules_io.export_rules(specs, fmt)}

    @app.get("/api/v1/rules/formats")
    def rules_formats():
        return {"formats": rules_io.known_formats()}

    @app.post("/api/v1/rules/reevaluate")
    def rules_reevaluate():
        with app.state.session_factory() as session:
            specs = rules_io.all_rules_from_db(session)
            vetoed = reevaluate_pending(session, specs)
        app.state.bus.emit(Event(kind="rules.reevaluated", payload={"vetoed": len(vetoed)}))
        return {"vetoed_post_ids": vetoed, "count": len(vetoed)}

    # ---- 资料库与偏好模块 (/api/v1/library, /api/v1/preference) ----

    @app.get("/api/v1/library")
    def library_list(
        cloud_status: str | None = Query(default=None),
        file_status: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ):
        with app.state.session_factory() as session:
            stmt = select(Post).order_by(Post.updated_at.desc())
            if cloud_status:
                stmt = stmt.where(Post.cloud_status == cloud_status)
            posts = session.execute(stmt.offset(offset).limit(limit)).scalars().all()
            items = []
            for p in posts:
                f_stmt = select(File).where(File.post_id == p.id)
                if file_status:
                    f_stmt = f_stmt.where(File.status == file_status)
                files = session.execute(f_stmt).scalars().all()
                if file_status and not files:
                    continue
                items.append(
                    {
                        "platform": p.platform,
                        "post_id": p.post_id,
                        "creator_id": p.creator_id,
                        "creator_name": p.creator_name,
                        "title": p.title,
                        "post_type": p.post_type,
                        "cloud_status": p.cloud_status,
                        "tags": p.tags,
                        "files": [
                            {
                                "id": f.id,
                                "page": f.page,
                                "status": f.status,
                                "retry_count": f.retry_count,
                                "last_error": f.last_error,
                                "local_path": f.local_path,
                            }
                            for f in sorted(files, key=lambda x: x.page)
                        ],
                    }
                )
            return {"items": items, "offset": offset, "limit": limit}

    @app.get("/api/v1/preference")
    def preference_status():
        enabled = importlib.util.find_spec("onnxruntime") is not None
        return {"enabled": enabled, "module": "preference"}

    # ---- 状态 (/api/v1/status) ----

    @app.get("/api/v1/status")
    def status():
        with app.state.session_factory() as session:
            jobs_total = session.execute(select(func.count(Job.id))).scalar() or 0
            accounts_total = session.execute(select(func.count(Account.id))).scalar() or 0
            file_rows = session.execute(select(File.status, func.count(File.id)).group_by(File.status)).all()
            file_counts = {st: cnt for st, cnt in file_rows}
        return {
            "version": __version__,
            "accounts_total": accounts_total,
            "jobs_total": jobs_total,
            "files": file_counts,
            "events_recent": len(app.state.bus.recent()),
        }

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
                except asyncio.TimeoutError:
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
