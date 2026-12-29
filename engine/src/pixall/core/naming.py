"""命名模板 DSL（FR-N1）。

- 新语法 `{placeholder}` 与 v1 旧语法 `%placeholder%` 双兼容。
- 非法文件名字符净化：剔除 `\\ / * ? : " < > |` 并去首尾空白。
- 一切占位符定义来自配置（L-01），本模块只做解析与渲染。
"""

from __future__ import annotations

import re

_ILLEGAL = re.compile(r'[\\/*?:"<>|\x00-\x1f]')
_ILLEGAL_KEEP_SLASH = re.compile(r'[\\*?:"<>|\x00-\x1f]')  # 保留 "/" 供模板目录结构使用

_PCT = re.compile(r"%([A-Za-z_][A-Za-z0-9_]*)%")
_BRACE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


class TemplateError(ValueError):
    """模板含未提供字段的占位符。"""


def render(template: str, fields: dict[str, object], *, strict: bool = True) -> str:
    """渲染模板。

    - strict=True：缺失字段抛 TemplateError（宁可失败不可写错名）。
    - strict=False：缺失字段渲染为空串（容忍副标题类可选字段）。
    - 占位符值逐个净化（含 "/" 剔除，防止标题注入目录层级）；
      模板骨架中的 "/" 视为目录分隔符，保留。
    """

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in fields and fields[key] is not None:
            return sanitize(str(fields[key]))
        if strict:
            raise TemplateError(f"missing field {key!r} for template {template!r}")
        return ""

    text = _PCT.sub(_sub, template)
    text = _BRACE.sub(_sub, text)
    return _sanitize_keep_slash(text)


def sanitize(name: str) -> str:
    """剔除文件系统非法字符（含 "/"）与控制字符，压缩空白，去首尾空白与点。"""
    name = _ILLEGAL.sub("", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip(" .")


def _sanitize_keep_slash(name: str) -> str:
    """模板骨架净化：保留 "/" 目录结构，剔除其余非法字符。"""
    name = _ILLEGAL_KEEP_SLASH.sub("", name)
    name = re.sub(r"[ \t]+", " ", name)
    return name.strip(" .")
