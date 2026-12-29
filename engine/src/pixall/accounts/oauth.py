"""PKCE 授权流（FR-A4）：`pixall login` 的核心逻辑，网络可注入（MockTransport 可测）。

流程：生成 code_verifier/challenge → 用户浏览器完成登录（含 2FA）→ 回调 URL 带 code
→ 用 code+verifier 换 refresh_token。gppt（get-pixivpy-token）同款语义。
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx


def generate_pkce_pair(*, nbytes: int = 32) -> tuple[str, str]:
    """返回 (code_verifier, code_challenge)。S256 方法。"""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(nbytes)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def build_authorize_url(cfg: dict, code_challenge: str) -> str:
    """登录页 URL（用户在浏览器完成登录，回调 URL 中取 code）。"""
    p = cfg["adapters"]["pixiv"]
    qs = urlencode(
        {
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "client": "pixiv-android",
        }
    )
    return f"{p['app_api_base']}/web/v1/login?{qs}"


def extract_code(callback_url: str) -> str:
    """从回调 URL 提取 code（用户可直接粘贴完整回调 URL）。"""
    qs = parse_qs(urlsplit(callback_url).query)
    code = qs.get("code", [None])[0]
    if not code:
        raise ValueError(f"no code in callback url: {callback_url!r}")
    return code


def _auth_headers(cfg: dict) -> dict[str, str]:
    """X-Client-Time/X-Client-Hash（Pixiv Android 签名头）。

    抄自 gallery-dl 与 pixez-flutter 的一致实现：
        X-Client-Hash = md5(X-Client-Time + HASH_SECRET)
    HASH_SECRET 是固定盐常量，不是 client_secret 的 md5。
    """
    p = cfg["adapters"]["pixiv"]
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    return {
        "X-Client-Time": ts,
        "X-Client-Hash": hashlib.md5((ts + p["hash_secret"]).encode()).hexdigest(),
        "User-Agent": p["user_agent"],
    }


async def exchange_code(
    cfg: dict, code: str, code_verifier: str, *, client: httpx.AsyncClient | None = None
) -> dict:
    """code + verifier → token 响应（含 refresh_token）。"""
    p = cfg["adapters"]["pixiv"]
    data = {
        "client_id": p["client_id"],
        "client_secret": p["client_secret"],
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": p["redirect_uri"],
        "code_verifier": code_verifier,
    }
    return await _token_post(cfg, data, client)


async def refresh_token(cfg: dict, refresh_token: str, *, client: httpx.AsyncClient | None = None) -> dict:
    """refresh_token → 新 token（Pixiv 可能轮换 refresh_token，调用方须立即写回）。

    实测刷新必须使用与授权一致的主 client_id / client_secret；独立 refresh 凭证对会被拒。
    """
    p = cfg["adapters"]["pixiv"]
    data = {
        "client_id": p["client_id"],
        "client_secret": p["client_secret"],
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "get_secure_url": "1",
    }
    return await _token_post(cfg, data, client)


async def _token_post(cfg: dict, data: dict, client: httpx.AsyncClient | None) -> dict:
    p = cfg["adapters"]["pixiv"]
    headers = _auth_headers(cfg)
    own = client is None
    if own:
        client = httpx.AsyncClient()
    try:
        resp = await client.post(f"{p['oauth_base']}/auth/token", data=data, headers=headers)
        if resp.status_code != 200:
            raise ValueError(f"token endpoint returned {resp.status_code}: {resp.text[:200]}")
        return resp.json()
    finally:
        if own:
            await client.aclose()
