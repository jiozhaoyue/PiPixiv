"""pximg CDN 防盗链（FR-A8）：Referer 必带 + 可选外置反代地址改写。"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit


def image_headers(cfg: dict, *, account_headers: dict | None = None) -> dict[str, str]:
    """图片下载通用头：Referer 必须（pximg 防盗链），UA 可被账号层覆盖。"""
    headers = {
        "Referer": cfg["net"]["pximg"]["referer"],
        "User-Agent": cfg["net"]["user_agent"],
    }
    if account_headers:
        headers.update(account_headers)
    return headers


def rewrite_via_proxy(url: str, proxy_base: str | None) -> str:
    """可选反代改写（PixivFE/PixivNow 思路）。

    proxy_base 形如 "https://i.example-proxy.invalid/prefix"（prefix 可空）：
    原 https://i.pximg.net/img/a.jpg → https://i.example-proxy.invalid/prefix/img/a.jpg
    为 None/空时原样返回。host 匹配检查由 proxied_url_or_direct 负责。
    """
    if not proxy_base:
        return url
    parts = urlsplit(url)
    if not parts.netloc:
        return url
    base = urlsplit(proxy_base)
    base_path = base.path.strip("/")
    new_path = "/" + "/".join(p for p in (base_path, parts.path.lstrip("/")) if p)
    return urlunsplit((base.scheme, base.netloc, new_path, parts.query, parts.fragment))


def proxied_url_or_direct(url: str, cfg: dict) -> str:
    """按配置决定是否走反代（[net.pximg].reverse_proxy_base 可选）。

    只有 pximg host 的 URL 会被改写；其他 URL（如 fanbox CDN）原样返回。
    """
    proxy_base = cfg["net"]["pximg"].get("reverse_proxy_base")
    if not proxy_base:
        return url
    declared_host = cfg["net"]["pximg"].get("host", "")
    parts = urlsplit(url)
    if declared_host and parts.netloc != declared_host:
        return url
    return rewrite_via_proxy(url, proxy_base)
