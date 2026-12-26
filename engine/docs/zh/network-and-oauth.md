# 网络与 OAuth 接入说明

[English](../en/network-and-oauth.md) · [后端规范](../../.trellis/spec/backend/crawler-and-accounts.md)

## 1. 网络可达性（中国大陆环境）

实测 `app-api.pixiv.net` 同时受 **DNS 污染**与 **TLS SNI 阻断**影响，单纯改 hosts 无效，必须走代理或合规反代。将 `pixall.example.toml` 复制为 `pixall.toml` 并配置：

```toml
[net]
proxy_url = "http://127.0.0.1:<port>"
```

请确保代理分流规则使 `pixiv.net` 与 `pximg.net` 走代理节点。

## 2. OAuth 签名与令牌刷新

- `X-Client-Time`：UTC ISO-8601 时间戳。
- `X-Client-Hash`：`md5(X-Client-Time + hash_secret)`（固定盐常量，非 `client_secret` 的 md5）。
- **刷新铁律**：刷新 `refresh_token` 必须使用主 `client_id` / `client_secret` 并携带 `get_secure_url=1`；独立 refresh 凭证对实测报错，已从默认配置与代码中彻底移除。
- **轮换写回**：Pixiv 可能在刷新时轮换 `refresh_token`，刷新必须在全局串行锁内完成并原子写回数据库。

## 3. 连通性自检

```bash
curl -x http://127.0.0.1:<port> -s -o /dev/null -w "%{http_code}\n" --max-time 8 \
  https://app-api.pixiv.net/v1/emoji
```

返回 `200` 或 `401` 均表示网络链路可达；`000` 表示代理或分流未通。
