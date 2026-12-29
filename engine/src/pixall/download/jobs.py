"""serve/CLI 共享任务执行器：通过平台注册表动态分派（发现 → 规则过滤 → 入库 → 并发下载）。"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from pixall.accounts.pool import AccountPool
from pixall.accounts.vault import vault_from_config
from pixall.adapters.registry import PlatformRegistry, build_default_registry
from pixall.core.circuit_breaker import CircuitBreaker
from pixall.core.ports import SourceSpec
from pixall.download.ingestion import ingest
from pixall.download.worker import DownloadWorker, JobControl, pardon_dead, retry_failed
from pixall.net.ratelimit import limiter_from_config
from pixall.rules import io as rules_io
from pixall.server.events import Event, EventBus
from pixall.storage.orm import Job, utcnow

logger = logging.getLogger(__name__)


class JobRunner:
    def __init__(
        self,
        cfg: dict,
        session_factory,
        bus: EventBus,
        *,
        archive_dir: str = ".",
        registry: PlatformRegistry | None = None,
    ) -> None:
        self.cfg = cfg
        self.session_factory = session_factory
        self.bus = bus
        self.archive_dir = archive_dir
        self.registry = registry or build_default_registry()
        self._lock = asyncio.Lock()
        self._controls: dict[str, JobControl] = {}

    def control_for(self, job_id: str) -> JobControl:
        ctrl = self._controls.get(job_id)
        if ctrl is None:
            ctrl = JobControl()
            self._controls[job_id] = ctrl
        return ctrl

    def pause(self, job_id: str) -> bool:
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return False
            self.control_for(job_id).pause()
            if job.status in ("pending", "running"):
                job.status = "paused"
                session.commit()
            self.bus.emit(Event("job.paused", {"id": job_id}))
            return True

    def resume(self, job_id: str) -> bool:
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return False
            self.control_for(job_id).resume()
            if job.status == "paused":
                job.status = "running"
                session.commit()
            self.bus.emit(Event("job.resumed", {"id": job_id}))
            return True

    def cancel(self, job_id: str) -> bool:
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return False
            self.control_for(job_id).cancel()
            if job.status in ("pending", "running", "paused"):
                job.status = "canceled"
                job.finished_at = utcnow()
                session.commit()
            self.bus.emit(Event("job.canceled", {"id": job_id}))
            return True

    def retry_failed(self, *, post_ids: list[str] | None = None) -> int:
        with self.session_factory() as session:
            return retry_failed(session, post_ids=post_ids)

    def pardon_dead(self, *, file_ids: list[str] | None = None) -> int:
        with self.session_factory() as session:
            return pardon_dead(session, file_ids=file_ids)

    async def run(self, job_id: str, *, dry_run: bool = False) -> dict[str, Any]:
        async with self._lock:
            return await self._execute(job_id, dry_run=dry_run)

    async def _execute(self, job_id: str, *, dry_run: bool = False) -> dict[str, Any]:
        ctrl = self.control_for(job_id)
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return {"error": "job not found"}
            if ctrl.canceled or job.status == "canceled":
                return {"canceled": True}
            job.status = "running"
            job.started_at = utcnow()
            job.error = ""
            session.commit()
            spec = SourceSpec(
                platform=job.source_platform,
                source_type=job.source_type,
                params=dict(job.source_params or {}),
            )
            bound_account_id = job.account_id
            self.bus.emit(
                Event(
                    "job.started", {"id": job_id, "platform": spec.platform, "source_type": spec.source_type}
                )
            )

            vault = vault_from_config(self.cfg)
            pool = AccountPool(session, vault, self.cfg)
            refresh_token_val: str | None = None
            fanbox_session_val: str | None = None
            routed_account_id: str | None = None
            try:
                acc = pool.route_for_source(spec.source_type, account_id=bound_account_id)
                routed_account_id = acc.id
                secret = pool.get_refresh_token(acc.id)
                if spec.platform == "fanbox":
                    fanbox_session_val = secret
                else:
                    refresh_token_val = secret
            except (ValueError, KeyError) as e:
                logger.info("job %s running without routed account: %s", job_id, e)

            rules = rules_io.all_rules_from_db(session)
            queued = vetoed = ok = failed = dead = cloud_deleted = canceled = 0
            proxy = (self.cfg.get("net") or {}).get("proxy_url") or None

            try:
                async with httpx.AsyncClient(
                    proxy=proxy,
                    timeout=self.cfg["net"]["timeout_seconds"],
                ) as client:
                    adapter = self.registry.create(
                        spec.platform,
                        self.cfg,
                        refresh_token=refresh_token_val,
                        fanbox_session_id=fanbox_session_val,
                        client=client,
                    )

                    async def _refresh_hook(new_refresh: str) -> None:
                        if not routed_account_id:
                            return
                        with self.session_factory() as s_refresh:
                            AccountPool(s_refresh, vault, self.cfg).write_back_token(
                                routed_account_id, new_refresh
                            )

                    app_api = getattr(adapter, "_api", None)
                    if app_api is not None:
                        hook = _refresh_hook if routed_account_id else None
                        await adapter.app_api.login(refresh_hook=hook)  # type: ignore[attr-defined]
                    dtos = await adapter.discover(spec)
                    novel_texts: dict[str, dict[str, Any]] = {}
                    for dto in dtos:
                        post, files = ingest(
                            session,
                            dto,
                            rules=rules,
                            context_account_id=routed_account_id,
                            context_target=str(
                                spec.params.get("user_id") or spec.params.get("creator_id") or ""
                            ),
                        )
                        if post is None:
                            vetoed += 1
                            continue
                        queued += len(files)
                        if dto.post_type == "novel" and dto.meta.get("novel_text"):
                            novel_texts[dto.post_id] = {
                                "text": dto.meta["novel_text"],
                                "userName": dto.meta.get("creator_name", ""),
                                "language": dto.meta.get("language", "zh"),
                            }
                    self.bus.emit(Event("job.discovered", {"id": job_id, "queued": queued, "vetoed": vetoed}))

                    if dry_run:
                        job.status = "done"
                        job.finished_at = utcnow()
                        session.commit()
                        result = {"discovered": len(dtos), "queued": queued, "vetoed": vetoed}
                        self.bus.emit(Event("job.done", {"id": job_id, **result}))
                        return result

                    raw_novel_fetcher = getattr(adapter, "get_novel_text", None)
                    if raw_novel_fetcher is not None and routed_account_id:

                        async def _novel_fetcher(nid: str, _fn=raw_novel_fetcher) -> dict[str, Any]:
                            return await _fn(nid, refresh_hook=_refresh_hook)

                        novel_fetcher = _novel_fetcher
                    else:
                        novel_fetcher = raw_novel_fetcher
                    worker = DownloadWorker(
                        session,
                        self.cfg,
                        client,
                        limiter_from_config(self.cfg),
                        breaker=CircuitBreaker(
                            max_consecutive_errors=self.cfg["breaker"]["max_consecutive_errors"]
                        ),
                        pool=pool,
                        archive_dir=self.archive_dir,
                        account_id=routed_account_id,
                        control=ctrl,
                        novel_text_fetcher=novel_fetcher,
                        novel_texts=novel_texts,
                    )
                    stats = await worker.run_once()
                    ok = stats.ok
                    failed = stats.failed
                    dead = stats.dead
                    cloud_deleted = stats.cloud_deleted
                    canceled = stats.canceled
            except Exception as e:
                logger.exception("job %s failed", job_id)
                job.status = "failed"
                job.error = str(e)[:1024]
                job.finished_at = utcnow()
                session.commit()
                self.bus.emit(Event("job.failed", {"id": job_id, "error": str(e)}))
                return {"error": str(e)}
            finally:
                self._controls.pop(job_id, None)

            job.status = "canceled" if ctrl.canceled else "done"
            job.finished_at = utcnow()
            session.commit()
            result = {
                "queued": queued,
                "vetoed": vetoed,
                "ok": ok,
                "failed": failed,
                "dead": dead,
                "cloud_deleted": cloud_deleted,
                "canceled": canceled,
            }
            self.bus.emit(Event("job.done", {"id": job_id, **result}))
            return result
