# Network & OAuth Setup

[简体中文](../zh/network-and-oauth.md) · [Backend Spec](../../.trellis/spec/backend/crawler-and-accounts.md)

## 1. Network Reachability (Mainland China)

Empirical testing shows `app-api.pixiv.net` faces both **DNS poisoning** and **TLS SNI blocking**; editing `hosts` alone does not bypass it. Copy `pixall.example.toml` to `pixall.toml` and configure a proxy:

```toml
[net]
proxy_url = "http://127.0.0.1:<port>"
```

Ensure routing rules forward both `pixiv.net` and `pximg.net` through the proxy node.

## 2. OAuth Signing & Token Refresh

- `X-Client-Time`: UTC ISO-8601 timestamp.
- `X-Client-Hash`: `md5(X-Client-Time + hash_secret)` (fixed salt constant, not `md5(client_secret)`).
- **Refresh rule**: Token refresh must use the primary `client_id` / `client_secret` pair with `get_secure_url=1`; the separate refresh credential pair failed live testing and has been removed from defaults and code.
- **Rotation write-back**: Pixiv may rotate `refresh_token` on refresh; refreshes run under a global serial lock and atomically persist the new token.

## 3. Connectivity Check

```bash
curl -x http://127.0.0.1:<port> -s -o /dev/null -w "%{http_code}\n" --max-time 8 \
  https://app-api.pixiv.net/v1/emoji
```

HTTP `200` or `401` confirms reachability; `000` indicates proxy or routing failure.
