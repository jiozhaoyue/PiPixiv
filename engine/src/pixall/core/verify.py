"""下载完整性校验：Content-Length 与落盘字节数强比对，不符即删除半成品。

纪律来源：v1 踩坑结论「断点坏图拦截」。不匹配时物理删除，交由上层标记 failed 重试。
"""

from __future__ import annotations

import os


def verify_content_length(path: str, expected_size: int | None) -> bool:
    """校验文件字节数；expected 为 None/负数视为无法校验，放行。不符即删除并返回 False。"""
    if expected_size is None or expected_size < 0:
        return True
    actual = os.path.getsize(path)
    if actual != expected_size:
        try:
            os.remove(path)
        except OSError:
            pass
        return False
    return True
