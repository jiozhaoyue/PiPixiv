"""PKCE 授权流测试（MockTransport，不碰真网）。"""

import httpx
import pytest

from pixall.accounts.oauth import (
    build_authorize_url,
    exchange_code,
    extract_code,
    generate_pkce_pair,
    refresh_token,
)

CFG = {
    "adapters": {
        "pixiv": {
            "app_api_base": "https://app-api.pixiv.net",
            "oauth_base": "https://oauth.test",
            "client_id": "cid",
            "client_secret": "csecret",
            "hash_secret": "test-salt",
            "redirect_uri": "https://app-api.pixiv.net/web/v1/users/auth/pixiv/callback",
            "user_agent": "PixivAndroidApp/test",
            "search_target_default": "partial_match_for_tags",
            "sort_default": "date_desc",
        }
    }
}


def test_pkce_pair_shape():
    v1, c1 = generate_pkce_pair()
    v2, c2 = generate_pkce_pair()
    assert v1 != v2 and c1 != c2
    import base64
    import hashlib

    assert base64.urlsafe_b64encode(hashlib.sha256(v1.encode()).digest()).decode().rstrip("=") == c1


def test_authorize_url_contains_challenge():
    _, challenge = generate_pkce_pair()
    url = build_authorize_url(CFG, challenge)
    assert "code_challenge=" + challenge in url
    assert "code_challenge_method=S256" in url
    assert url.startswith("https://app-api.pixiv.net/web/v1/login")


def test_extract_code():
    assert extract_code("https://callback.test/?code=abc123&via=app") == "abc123"
    with pytest.raises(ValueError):
        extract_code("https://callback.test/?via=app")


def test_exchange_code_posts_pkce_fields():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["data"] = dict(request.url.params) if request.url.params else {}
        captured["headers"] = dict(request.headers)
        body = request.read().decode()
        captured["form"] = dict(pair.split("=", 1) for pair in body.split("&") if "=" in pair)
        return httpx.Response(200, json={"access_token": "AT", "refresh_token": "RT"})

    verifier, challenge = generate_pkce_pair()
    transport = httpx.MockTransport(handler)
    token = httpx.AsyncClient(transport=transport)
    result = __import__("asyncio").run(exchange_code(CFG, "thecode", verifier, client=token))
    assert result["refresh_token"] == "RT"
    assert captured["url"] == "https://oauth.test/auth/token"
    assert captured["form"]["grant_type"] == "authorization_code"
    assert captured["form"]["code"] == "thecode"
    assert captured["form"]["code_verifier"] == verifier
    assert "x-client-hash" in captured["headers"]  # httpx 头名小写化


def test_refresh_token_grant_type():
    def handler(request: httpx.Request) -> httpx.Response:
        body = request.read().decode()
        form = dict(pair.split("=", 1) for pair in body.split("&") if "=" in pair)
        assert form["grant_type"] == "refresh_token"
        assert form["refresh_token"] == "old-rt"
        assert form["client_id"] == "cid"
        assert form["client_secret"] == "csecret"
        assert form["get_secure_url"] == "1"
        return httpx.Response(200, json={"access_token": "AT2", "refresh_token": "new-rt"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    result = __import__("asyncio").run(refresh_token(CFG, "old-rt", client=client))
    assert result["access_token"] == "AT2"
