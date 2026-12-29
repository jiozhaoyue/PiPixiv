"""JSON sidecar 双写（FR-C6/S7）：Local First——本地 JSON 为第一公民事实。

目录结构（v1 设计手册同构）：
  archive/<creator_dir>/author_profile.json
  archive/<creator_dir>/works_metadata.json
"""

from __future__ import annotations

import json
import os
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from pixall.storage.orm import File, Post

_ILLEGAL = re.compile(r'[\\/*?:"<>|]')


def creator_dir(archive_root: str, creator_id: str, creator_name: str = "") -> str:
    clean_name = _ILLEGAL.sub("", creator_name).strip(" .") if creator_name else ""
    name = f"{clean_name} ({creator_id})" if clean_name else str(creator_id)
    target = os.path.join(archive_root, _ILLEGAL.sub("", name))
    # 画师改名/补全名称时复用旧 creator_id 目录，避免分裂双目录
    if clean_name:
        legacy = os.path.join(archive_root, _ILLEGAL.sub("", str(creator_id)))
        if os.path.isdir(legacy) and not os.path.exists(target):
            try:
                os.rename(legacy, target)
            except OSError:
                return legacy
    return target


def write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def post_to_dict(post: Post, files: list[File]) -> dict:
    return {
        "post_id": post.post_id,
        "platform": post.platform,
        "creator_id": post.creator_id,
        "creator_name": post.creator_name,
        "title": post.title,
        "type": post.post_type,
        "page_count": post.page_count,
        "tags": post.tags,
        "cloud_status": post.cloud_status,
        "files": [
            {
                "page": f.page,
                "url": f.url,
                "local_path": f.local_path,
                "status": f.status,
                "retry_count": f.retry_count,
                "last_error": f.last_error,
            }
            for f in sorted(files, key=lambda x: x.page)
        ],
        "updated_at": post.updated_at.isoformat() if post.updated_at else None,
    }


def write_sidecar_for_post(session: Session, archive_root: str, post: Post) -> None:
    """落盘作品元数据到画师目录（含该作品全部文件行）。"""
    files = session.execute(select(File).where(File.post_id == post.id)).scalars().all()
    d = creator_dir(archive_root, post.creator_id, post.creator_name)
    write_json(os.path.join(d, f"{post.post_id}.json"), post_to_dict(post, list(files)))
    # 聚合 works_metadata.json：重读该画师全部作品（保持幂等全量快照）
    rows = session.execute(
        select(File, Post).join(Post, Post.id == File.post_id).where(Post.creator_id == post.creator_id)
    ).all()
    by_post: dict[str, Post] = {}
    by_files: dict[str, list[File]] = {}
    for f, p in rows:
        by_post.setdefault(p.id, p)
        by_files.setdefault(p.id, []).append(f)
    works = [post_to_dict(by_post[pid], by_files[pid]) for pid in by_post]
    write_json(
        os.path.join(d, "works_metadata.json"),
        {"creator_id": post.creator_id, "creator_name": post.creator_name, "works": works},
    )
