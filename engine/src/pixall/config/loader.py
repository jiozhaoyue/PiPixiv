"""三层配置加载（FR-C7/C8，L-01/L-03）。

优先级：CLI 覆盖 > 环境变量（PIXALL_ 前缀，双下划线分层） > 用户文件 > 随包默认文件。
默认值唯一来源：pixall/config/defaults.toml；Python 代码里不出现业务默认值。

用户文件发现顺序（首个存在者生效，可用 PIXALL_CONFIG 强制指定）：
1. $PIXALL_CONFIG
2. ./pixall.toml
3. ~/.config/pixall/config.toml
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib as _toml
else:  # pragma: no cover - 3.10 分支
    import tomli as _toml

ENV_PREFIX = "PIXALL_"

_DEFAULTS_PATH = Path(__file__).with_name("defaults.toml")


def _deep_merge(base: dict[str, Any], overlay: Mapping[str, Any]) -> dict[str, Any]:
    """dict 逐键深合并；overlay 覆盖 base，嵌套节递归。"""
    out = dict(base)
    for key, val in overlay.items():
        if isinstance(val, Mapping) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], val)
        else:
            out[key] = val
    return out


def _parse_scalar(raw: str) -> Any:
    """环境变量值按 TOML 标量语义解析；解析失败按字符串处理。"""
    try:
        return _toml.loads(f"v = {raw}")["v"]
    except Exception:
        return raw


def _env_layer(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """PIXALL_SECTION__KEY=value → {section: {key: value}}（大小写不敏感）。"""
    env = os.environ if env is None else env
    layer: dict[str, Any] = {}
    for key, raw in env.items():
        if not key.upper().startswith(ENV_PREFIX):
            continue
        parts = key[len(ENV_PREFIX):].lower().split("__")
        if not parts or not all(parts):
            continue
        node = layer
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = _parse_scalar(raw)
    return layer


def find_user_config(env: Mapping[str, str] | None = None) -> Path | None:
    """按发现顺序返回用户配置文件路径；无则 None。"""
    env = os.environ if env is None else env
    forced = env.get("PIXALL_CONFIG")
    if forced:
        p = Path(forced)
        return p if p.is_file() else None
    candidates = [
        Path.cwd() / "pixall.toml",
        Path.home() / ".config" / "pixall" / "config.toml",
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def load_config(
    *,
    file_path: Path | None = None,
    env: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """加载合并后的配置 dict。

    file_path: 显式指定用户配置（跳过发现逻辑）；None 时走 find_user_config。
    overrides: CLI 覆盖层，形如 {"engine": {"download_workers": 8}}。
    """
    with open(_DEFAULTS_PATH, "rb") as f:
        merged = _toml.load(f)
    user_path = file_path if file_path is not None else find_user_config(env)
    if user_path is not None and user_path.is_file():
        with open(user_path, "rb") as f:
            merged = _deep_merge(merged, _toml.load(f))
    merged = _deep_merge(merged, _env_layer(env))
    if overrides:
        merged = _deep_merge(merged, overrides)
    return merged
