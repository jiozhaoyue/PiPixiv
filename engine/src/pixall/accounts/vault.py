"""Fail-Closed 凭据保险库：桌面优先系统 keyring，服务端强制 AES-256-GCM AEAD 加密。

红线：
- 严禁静默退回明文（plain:）或弱 XOR 混淆；
- AEAD 密钥来源：构造参数 > 环境变量 > 权限 0600 密钥文件；
- 缺失密钥且无可用系统 keyring 时立即抛 VaultKeyError 阻断启动与存取；
- 日志与异常文本严禁回显凭据或密钥原文。
"""

from __future__ import annotations

import base64
import hashlib
import os
import stat
import uuid
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_AEAD_PREFIX = "aead:v1:"
_KEYRING_PREFIX = "keyring:"
_NONCE_SIZE = 12


class VaultKeyError(ValueError):
    """保险库缺少合法密钥或可用系统钥匙环（Fail-Closed）。"""


def _read_key_file(path_str: str) -> str:
    path = Path(path_str)
    if not path.is_file():
        raise VaultKeyError(f"vault key file not found: {path.name}")
    if os.name == "posix":
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise VaultKeyError(f"vault key file {path.name} must have mode 0600 (no group/other access)")
    key = path.read_text(encoding="utf-8").strip()
    if not key:
        raise VaultKeyError(f"vault key file {path.name} is empty")
    return key


def _derive_aead_key(raw_key: str) -> bytes:
    return hashlib.sha256(raw_key.encode("utf-8")).digest()


def _load_keyring_module() -> Any | None:
    try:
        import keyring
    except ImportError:
        return None
    backend = keyring.get_keyring()
    module_name = type(backend).__module__.lower()
    if "fail" in module_name or "null" in module_name:
        return None
    priority = getattr(backend, "priority", 0)
    if isinstance(priority, int | float) and priority <= 0:
        return None
    return keyring


class TokenVault:
    def __init__(
        self,
        key: str | None = None,
        *,
        key_env: str = "PIXALL_TOKEN_KEY",
        key_file: str | None = None,
        key_file_env: str = "PIXALL_TOKEN_KEY_FILE",
        backend: str = "auto",
        keyring_service: str = "pixall",
        keyring_backend: Any | None = None,
    ) -> None:
        if backend not in ("auto", "aead", "keyring"):
            raise ValueError(f"unknown vault backend: {backend}")
        self._backend = backend
        self._key_env = key_env
        self._key_file_env = key_file_env
        self._keyring_service = keyring_service
        self._keyring = keyring_backend
        self._keyring_probed = keyring_backend is not None

        resolved_key = key
        if resolved_key is None:
            env_val = os.environ.get(key_env, "")
            if env_val:
                resolved_key = env_val
            else:
                file_path = key_file or os.environ.get(key_file_env, "")
                if file_path:
                    resolved_key = _read_key_file(file_path)
        self._key = resolved_key or ""
        self._aead = AESGCM(_derive_aead_key(self._key)) if self._key else None

    def _get_keyring(self) -> Any | None:
        if not self._keyring_probed:
            self._keyring = _load_keyring_module()
            self._keyring_probed = True
        return self._keyring

    @property
    def has_key(self) -> bool:
        return self._aead is not None

    @property
    def has_keyring(self) -> bool:
        return self._get_keyring() is not None

    def ensure_ready(self) -> str:
        """校验保险库已就绪；返回实际启用的后端名（aead/keyring），否则 Fail-Closed 抛错。"""
        if self._backend == "aead":
            if self._aead is None:
                raise VaultKeyError(
                    f"AEAD vault key required: set {self._key_env} or {self._key_file_env} (mode 0600)"
                )
            return "aead"
        if self._backend == "keyring":
            if self._get_keyring() is None:
                raise VaultKeyError("system keyring backend unavailable; install keyring or use aead backend")
            return "keyring"
        # auto: 显式配置了密钥优先 AEAD（适合容器/服务/CI）；否则探测系统 keyring
        if self._aead is not None:
            return "aead"
        if self._get_keyring() is not None:
            return "keyring"
        raise VaultKeyError(
            f"no vault backend ready: set {self._key_env}/{self._key_file_env} (mode 0600) or enable system keyring"
        )

    def seal(self, raw: str) -> str:
        if not raw:
            return ""
        mode = self.ensure_ready()
        if mode == "keyring":
            kr = self._get_keyring()
            ref = uuid.uuid4().hex
            kr.set_password(self._keyring_service, ref, raw)
            return f"{_KEYRING_PREFIX}{self._keyring_service}:{ref}"
        assert self._aead is not None
        nonce = os.urandom(_NONCE_SIZE)
        ct = self._aead.encrypt(nonce, raw.encode("utf-8"), None)
        return _AEAD_PREFIX + base64.urlsafe_b64encode(nonce + ct).decode("ascii")

    def open(self, sealed: str) -> str:
        if not sealed:
            return ""
        if sealed.startswith(_KEYRING_PREFIX):
            rest = sealed[len(_KEYRING_PREFIX) :]
            if ":" not in rest:
                raise ValueError("malformed keyring token reference")
            service, ref = rest.split(":", 1)
            kr = self._get_keyring()
            if kr is None:
                raise VaultKeyError("system keyring backend unavailable to open token")
            val = kr.get_password(service, ref)
            if val is None:
                raise ValueError("keyring entry not found")
            return val
        if sealed.startswith(_AEAD_PREFIX):
            if self._aead is None:
                raise VaultKeyError(
                    f"vault key required ({self._key_env} or {self._key_file_env}) to open token"
                )
            try:
                blob = base64.urlsafe_b64decode(sealed[len(_AEAD_PREFIX) :].encode("ascii"))
                if len(blob) <= _NONCE_SIZE:
                    raise ValueError("ciphertext too short")
                nonce, ct = blob[:_NONCE_SIZE], blob[_NONCE_SIZE:]
                return self._aead.decrypt(nonce, ct, None).decode("utf-8")
            except InvalidTag as exc:
                raise ValueError("failed to decrypt token") from exc
            except Exception as exc:
                raise ValueError("invalid sealed token payload") from exc
        raise ValueError("unsupported token seal format")

    def delete(self, sealed: str) -> None:
        """删除 accounts 记录时同步清理 keyring 中的真实凭据。"""
        if not sealed.startswith(_KEYRING_PREFIX):
            return
        rest = sealed[len(_KEYRING_PREFIX) :]
        if ":" not in rest:
            return
        service, ref = rest.split(":", 1)
        kr = self._get_keyring()
        if kr is None:
            return
        try:
            kr.delete_password(service, ref)
        except Exception:
            pass

    @staticmethod
    def mask(raw_or_sealed: str) -> str:
        if not raw_or_sealed:
            return ""
        tail = raw_or_sealed[-4:] if len(raw_or_sealed) >= 4 else "****"
        return f"***{tail}"


def vault_from_config(cfg: dict[str, Any]) -> TokenVault:
    """从配置字典构造 Fail-Closed TokenVault。"""
    acc_cfg = cfg.get("accounts") or {}
    return TokenVault(
        key_env=acc_cfg.get("vault_key_env", "PIXALL_TOKEN_KEY"),
        key_file=acc_cfg.get("vault_key_file") or None,
        key_file_env=acc_cfg.get("vault_key_file_env", "PIXALL_TOKEN_KEY_FILE"),
        backend=acc_cfg.get("vault_backend", "auto"),
        keyring_service=acc_cfg.get("vault_keyring_service", "pixall"),
    )
