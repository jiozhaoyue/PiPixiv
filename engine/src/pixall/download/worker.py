"""下载 worker（P1 加固）：真并发 + 404/死信分离 + 任务控制 + 小说正文 + postproc 消费。

状态机纪律：
- pending → downloading → downloaded（落盘且校验非空/Content-Length 通过，写历史 + sidecar + postproc 入队）；
- HTTP 404：仅置 Post.cloud_status = "deleted"，保留本地已下文件作绝版归档；未下文件置 failed（非 dead），不触发熔断器；
- 非 404 失败：retry_count + 1，超过 max_retries 才进 dead，否则置 failed；
- retry_failed() 仅重置 active 作品的 failed 行，绝不触碰 dead 与 deleted；
- pardon_dead() 显式特赦 dead 行并清零 retry_count。
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from pixall.accounts.pool import AccountPool
from pixall.adapters.pixiv.api_app import APIError, NotFound, RateLimited
from pixall.core.circuit_breaker import CircuitBreaker, CircuitBreakerTripped
from pixall.core.naming import render
from pixall.core.scheduling import PendingItem, order_pending
from pixall.download.sidecar import creator_dir as _creator_dir
from pixall.download.sidecar import write_sidecar_for_post
from pixall.net.fetcher import AsyncDownloader
from pixall.net.pximg import image_headers, proxied_url_or_direct
from pixall.postproc.novel_epub import write_epub
from pixall.postproc.novel_txt import write_novel_txt
from pixall.postproc.ugoira import convert as convert_ugoira
from pixall.postproc.ugoira import load_delays
from pixall.storage.orm import DownloadHistory, File, Post

logger = logging.getLogger(__name__)

NovelTextFetcher = Callable[[str], Awaitable[dict[str, Any]]]


class JobControl:
    """单任务协程控制信号：pause / resume / cancel。"""

    def __init__(self) -> None:
        self._resume_event = asyncio.Event()
        self._resume_event.set()
        self._cancel_event = asyncio.Event()

    @property
    def paused(self) -> bool:
        return not self._resume_event.is_set()

    @property
    def canceled(self) -> bool:
        return self._cancel_event.is_set()

    def pause(self) -> None:
        self._resume_event.clear()

    def resume(self) -> None:
        self._resume_event.set()

    def cancel(self) -> None:
        self._cancel_event.set()
        self._resume_event.set()  # 唤醒处于暂停等待的协程以便立即退出

    async def wait_if_paused(self) -> bool:
        """若被暂停则等待恢复；返回 True 表示已取消。"""
        while not self._resume_event.is_set():
            if self._cancel_event.is_set():
                return True
            await self._resume_event.wait()
        return self._cancel_event.is_set()


@dataclass
class WorkerStats:
    ok: int = 0
    failed: int = 0
    dead: int = 0
    cloud_deleted: int = 0
    canceled: int = 0
    skipped_history: int = 0
    postproc_ok: int = 0
    postproc_failed: int = 0
    errors: list[str] = field(default_factory=list)


def retry_failed(session: Session, *, post_ids: list[str] | None = None) -> int:
    """仅重试 active 作品中 status=='failed' 的行；严禁触碰 dead 与 cloud_status=='deleted'。"""
    stmt = (
        select(File)
        .join(Post, Post.id == File.post_id)
        .where(File.status == "failed", Post.cloud_status == "active")
    )
    if post_ids is not None:
        stmt = stmt.where(Post.post_id.in_(post_ids))
    rows = list(session.execute(stmt).scalars().all())
    for row in rows:
        row.status = "pending"
    session.commit()
    return len(rows)


def pardon_dead(session: Session, *, file_ids: list[str] | None = None) -> int:
    """显式特赦死信（dead → pending，retry_count 清零）。"""
    stmt = select(File).where(File.status == "dead")
    if file_ids is not None:
        stmt = stmt.where(File.id.in_(file_ids))
    rows = list(session.execute(stmt).scalars().all())
    for row in rows:
        row.status = "pending"
        row.retry_count = 0
        row.last_error = ""
    session.commit()
    return len(rows)


def _atomic_write_novel_txt(dest: str, *, title: str, creator: str, text: str) -> None:
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    tmp = dest + ".part"
    try:
        write_novel_txt(tmp, title=title, creator=creator, chapters=[{"title": title, "text": text}])
        if not os.path.isfile(tmp) or os.path.getsize(tmp) <= 0:
            raise OSError("generated novel txt is empty")
        os.replace(tmp, dest)
    except Exception:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise


class DownloadWorker:
    def __init__(
        self,
        session: Session,
        cfg: dict,
        client: httpx.AsyncClient,
        limiter,
        breaker: CircuitBreaker | None = None,
        pool: AccountPool | None = None,
        archive_dir: str = ".",
        postproc_queue: list | None = None,
        *,
        account_id: str | None = None,
        control: JobControl | None = None,
        novel_text_fetcher: NovelTextFetcher | None = None,
        novel_texts: dict[str, dict[str, Any]] | None = None,
        ugoira_metas: dict[str, dict[str, Any]] | None = None,
        ugoira_runner=None,
    ) -> None:
        self.session = session
        self.cfg = cfg
        self.archive_dir = archive_dir
        self.queue: list[tuple[str, int]] = postproc_queue if postproc_queue is not None else []
        self.postproc_done: list[tuple[str, int]] = []
        self._postproc_inbox: list[tuple[str, int]] = []
        self._novel_cache: dict[str, dict[str, Any]] = dict(novel_texts or {})
        self._novel_fetcher = novel_text_fetcher
        self._ugoira_metas: dict[str, dict[str, Any]] = dict(ugoira_metas or {})
        self._ugoira_runner = ugoira_runner
        self._account_id = account_id
        self.control = control or JobControl()
        headers_factory = (lambda: image_headers(cfg)) if cfg["net"]["pximg"].get("host") else None
        self.breaker = breaker or CircuitBreaker(
            max_consecutive_errors=cfg["breaker"]["max_consecutive_errors"]
        )
        self.downloader = AsyncDownloader(client, limiter, self.breaker, headers_factory=headers_factory)
        self.pool = pool

    def claim_pending(self) -> list[tuple[File, Post]]:
        """取全部 pending 行 + 所属作品，按防饥饿策略排序。"""
        rows = self.session.execute(
            select(File, Post).join(Post, Post.id == File.post_id).where(File.status == "pending")
        ).all()
        items = [
            PendingItem(image_id=f.id, artist_id=post.creator_id, post_id=post.post_id, page=f.page)
            for f, post in rows
        ]
        strategy = self.cfg["engine"]["scheduling_strategy"]
        ordered_ids = [it.image_id for it in order_pending(items, strategy)]
        by_id = {f.id: (f, post) for f, post in rows}
        return [by_id[i] for i in ordered_ids if i in by_id]

    def _dest_for(self, post: Post, file: File, page: int) -> str:
        full_creator_dir = _creator_dir(self.archive_dir, post.creator_id, post.creator_name)
        rel_creator_dir = os.path.basename(full_creator_dir) or "unknown"
        tpl = self.cfg["naming"]["dir_template"]
        sub = render(
            tpl,
            {
                "creator_dir": rel_creator_dir,
                "creator_id": post.creator_id,
                "creator_name": post.creator_name or post.creator_id,
            },
        )
        name = render(
            self.cfg["naming"]["template"],
            {
                "image_id": post.post_id,
                "post_id": post.post_id,
                "page": page,
                "title": post.title,
                "creator_id": post.creator_id,
                "creator_name": post.creator_name or post.creator_id,
            },
        )
        ext = ".txt" if post.post_type == "novel" else ""
        if not ext and file.url and "." in file.url.split("/")[-1]:
            ext = "." + file.url.split("/")[-1].rsplit(".", 1)[1].split("?")[0][:8]
        return f"{self.archive_dir}/{sub}/{name}{ext}".replace("\\", "/")

    async def run_once(self) -> WorkerStats:
        """单轮并发执行：按 download_workers 信号量消费全部 pending 并排空后处理队列。"""
        stats = WorkerStats()
        batch = self.claim_pending()
        if not batch:
            return stats

        workers = max(1, int(self.cfg["engine"].get("download_workers", 1)))
        sem = asyncio.Semaphore(workers)
        stop_event = asyncio.Event()
        tripped_exc: list[CircuitBreakerTripped] = []

        async def _run_item(file: File, post: Post) -> None:
            if stop_event.is_set() or self.control.canceled:
                stats.canceled += 1
                return
            if await self.control.wait_if_paused():
                stats.canceled += 1
                return
            async with sem:
                if stop_event.is_set() or self.control.canceled:
                    stats.canceled += 1
                    return
                if await self.control.wait_if_paused():
                    stats.canceled += 1
                    return
                try:
                    ok, status_tag = await self._download_file(post, file)
                except CircuitBreakerTripped as exc:
                    stop_event.set()
                    if not tripped_exc:
                        tripped_exc.append(exc)
                    if file.status == "downloading":
                        file.status = "pending"
                        self.session.commit()
                    return
                if ok:
                    stats.ok += 1
                elif status_tag == "cloud_deleted":
                    stats.cloud_deleted += 1
                elif status_tag == "dead":
                    stats.dead += 1
                elif status_tag == "canceled":
                    stats.canceled += 1
                else:
                    stats.failed += 1
                    if status_tag:
                        stats.errors.append(f"{post.post_id}#p{file.page}: {status_tag}")

        await asyncio.gather(*(_run_item(file, post) for file, post in batch))
        await self.drain_postproc(stats)

        if tripped_exc:
            logger.warning("circuit breaker tripped mid-batch; remaining items left pending")
            raise tripped_exc[0]
        return stats

    async def _download_file(self, post: Post, file: File) -> tuple[bool, str | None]:
        if file.status != "pending":
            return True, None
        if post.post_type == "novel" or file.url.startswith("novel://"):
            return await self._download_novel(post, file)
        if not file.url:
            # 深海探索：只有缩略图 URL 的候选，跳过原图升级
            return True, None

        file.status = "downloading"
        self.session.commit()
        dest = self._dest_for(post, file, file.page)
        url = proxied_url_or_direct(file.url, self.cfg)
        try:
            ok, err = await self.downloader.download_to(url, dest)
        except CircuitBreakerTripped:
            file.status = "pending"
            self.session.commit()
            raise
        if ok:
            self._record_pool_success()
            self._mark_downloaded(file, post, dest)
            return True, None

        if err and "HTTP 429" in err:
            self._record_pool_429()
        return self._handle_failure(post, file, err or "download failed")

    async def _download_novel(self, post: Post, file: File) -> tuple[bool, str | None]:
        file.status = "downloading"
        self.session.commit()
        payload = self._novel_cache.get(post.post_id)
        if payload is None:
            if self._novel_fetcher is None:
                return self._handle_failure(post, file, "novel text fetcher unavailable")
            self.breaker.guard()
            try:
                payload = await self._novel_fetcher(post.post_id)
                self._novel_cache[post.post_id] = payload
            except NotFound:
                return self._handle_failure(post, file, "HTTP 404")
            except RateLimited as exc:
                self.breaker.record_failure()
                self._record_pool_429()
                return self._handle_failure(post, file, f"HTTP 429: {exc}")
            except APIError as exc:
                self.breaker.record_failure()
                return self._handle_failure(post, file, str(exc))
            except Exception as exc:  # noqa: BLE001 — 网络边界转失败状态机
                self.breaker.record_failure()
                return self._handle_failure(post, file, str(exc))

        text = str(payload.get("text") or "").strip()
        if not text:
            return self._handle_failure(post, file, "empty novel text")

        dest = self._dest_for(post, file, file.page)
        creator = str(payload.get("userName") or post.creator_name or post.creator_id)
        try:
            _atomic_write_novel_txt(dest, title=post.title, creator=creator, text=text)
        except OSError as exc:
            return self._handle_failure(post, file, f"write failed: {exc}")

        self.breaker.record_success()
        self._record_pool_success()
        self._mark_downloaded(file, post, dest)
        return True, None

    def _handle_failure(self, post: Post, file: File, err: str) -> tuple[bool, str | None]:
        # 404 彻底与死信分离：仅标记云端 deleted，保留本地已有绝版文件
        if "HTTP 404" in err:
            post.cloud_status = "deleted"
            file.last_error = "HTTP 404 (cloud deleted)"
            if file.local_path and os.path.isfile(file.local_path) and os.path.getsize(file.local_path) > 0:
                file.status = "downloaded"
            else:
                file.status = "failed"
            self.session.commit()
            logger.info("post cloud deleted (404): post=%s page=%d", post.post_id, file.page)
            return False, "cloud_deleted"

        file.retry_count += 1
        file.last_error = err[:1024]
        if file.retry_count > self.cfg["engine"]["max_retries"]:
            file.status = "dead"
            self.session.commit()
            logger.info("file dead (max_retries): post=%s page=%d", post.post_id, file.page)
            return False, "dead"
        file.status = "failed"
        self.session.commit()
        return False, err

    def _mark_downloaded(self, file: File, post: Post, dest: str) -> None:
        file.status = "downloaded"
        file.local_path = dest
        file.last_error = ""
        existing_hist = self.session.execute(
            select(DownloadHistory).where(
                DownloadHistory.platform == post.platform,
                DownloadHistory.post_id == post.post_id,
                DownloadHistory.page == file.page,
            )
        ).scalar_one_or_none()
        if existing_hist is None:
            self.session.add(
                DownloadHistory(
                    platform=post.platform,
                    post_id=post.post_id,
                    page=file.page,
                    url=file.url,
                )
            )
        self.session.commit()
        write_sidecar_for_post(self.session, self.archive_dir, post)
        item = (post.id, file.page)
        self.queue.append(item)
        self._postproc_inbox.append(item)

    async def drain_postproc(self, stats: WorkerStats | None = None) -> None:
        """真实消费后处理队列；任何后处理失败均不损坏原始已下载文件。"""
        while self._postproc_inbox:
            post_pk, page = self._postproc_inbox.pop(0)
            ok = self._run_postproc_item(post_pk, page)
            self.postproc_done.append((post_pk, page))
            if stats is not None:
                if ok:
                    stats.postproc_ok += 1
                else:
                    stats.postproc_failed += 1

    def _run_postproc_item(self, post_pk: str, page: int) -> bool:
        post = self.session.get(Post, post_pk)
        if post is None:
            return True
        file = self.session.execute(
            select(File).where(File.post_id == post.id, File.page == page)
        ).scalar_one_or_none()
        if file is None or not file.local_path:
            return True

        try:
            if post.post_type == "novel":
                payload = self._novel_cache.get(post.post_id) or {}
                text = str(payload.get("text") or "").strip()
                if not text:
                    return True
                epub_path = str(Path(file.local_path).with_suffix(".epub"))
                creator = str(payload.get("userName") or post.creator_name or post.creator_id)
                lang = str(payload.get("language") or payload.get("lang") or "zh")
                series = payload.get("seriesTitle") or None
                cover_path = payload.get("cover_path")
                write_epub(
                    epub_path,
                    title=post.title,
                    creator=creator,
                    chapters=[{"title": post.title, "text": text}],
                    cover_path=cover_path,
                    language=lang,
                    series=series,
                )
                return True

            if post.post_type == "ugoira":
                fmt = (self.cfg.get("postproc") or {}).get("ugoira_format", "none")
                meta = self._ugoira_metas.get(post.post_id)
                if fmt != "none" and meta and file.local_path.lower().endswith(".zip"):
                    out_path = str(Path(file.local_path).with_suffix(f".{fmt}"))
                    delays = load_delays(meta)
                    ffmpeg_bin = (self.cfg.get("postproc") or {}).get("ffmpeg_bin", "ffmpeg")
                    return convert_ugoira(
                        file.local_path,
                        delays,
                        out_path,
                        fmt=fmt,
                        ffmpeg_bin=ffmpeg_bin,
                        runner=self._ugoira_runner,
                    )
            return True
        except Exception as exc:  # noqa: BLE001 — 后处理失败绝不损坏原文件或拖垮批次
            logger.warning("postproc failed for post=%s page=%d: %s", post.post_id, page, exc)
            return False

    def _record_pool_success(self) -> None:
        if self.pool is not None and self._account_id:
            try:
                self.pool.record_request_success(self._account_id)
            except Exception:
                pass

    def _record_pool_429(self) -> None:
        if self.pool is not None and self._account_id:
            try:
                self.pool.record_request_429(self._account_id)
            except Exception:
                pass
