"""物理快照版本控制（FR-D8，v1 纪律移植）。

判定（detect_update）：
- none：无变化；
- text：仅标题/标签变化 → 只改 DB，不动文件；
- physical：页数或文件 URL 结构变化 → 旧目录改名 `__backup_{pid}_{日期}` 留作离线备份，
  该作品文件全部重置 pending 重新下载。
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from pixall.core.ports import PostDTO
from pixall.storage.orm import File, Post


def detect_update(old: Post, dto: PostDTO, old_files: list[File]) -> str:
    old_urls = {f.url for f in old_files} - {"", "novel://text"}
    if old.page_count != dto.page_count or (dto.file_urls and set(dto.file_urls) != old_urls):
        return "physical"
    if old.title != dto.title or (old.tags or []) != list(dto.tags):
        return "text"
    return "none"


def apply_update(session: Session, old: Post, dto: PostDTO, archive_root: str,
                 *, creator_name: str = "") -> str:
    """按判定结果应用更新；返回动作名（none/text/physical）。"""
    from pixall.download.ingestion import upsert_post
    from pixall.download.sidecar import creator_dir as _dir

    old_files = list(session.execute(select(File).where(File.post_id == old.id)).scalars())
    action = detect_update(old, dto, old_files)
    if action == "none":
        return action
    if action == "text":
        old.title = dto.title
        old.tags = list(dto.tags)
        session.commit()
        return action

    # physical：旧目录改名备份 → 更新/补齐页文件并全部重置 pending
    resolved_name = creator_name or old.creator_name
    d = _dir(archive_root, old.creator_id, resolved_name)
    if os.path.isdir(d):
        stamp = (old.updated_at or datetime.now(timezone.utc)).strftime("%Y%m%d")
        backup = f"{d}__backup_{old.post_id}_{stamp}"
        if not os.path.exists(backup):
            os.rename(d, backup)
    by_page = {f.page: f for f in old_files}
    if dto.file_urls:
        for page, url in enumerate(dto.file_urls):
            if page in by_page:
                f = by_page[page]
                f.url = url
                f.status = "pending"
                f.retry_count = 0
                f.local_path = ""
                f.last_error = ""
            else:
                session.add(File(post_id=old.id, page=page, url=url, status="pending"))
        for page, f in by_page.items():
            if page >= len(dto.file_urls):
                f.status = "pending"
                f.retry_count = 0
                f.local_path = ""
                f.last_error = ""
    else:
        for f in old_files:
            f.status = "pending"
            f.retry_count = 0
            f.local_path = ""
            f.last_error = ""
    session.commit()
    upsert_post(session, dto)  # 刷新文本与页数字段（幂等）
    return action
