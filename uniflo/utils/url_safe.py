"""HTTP(S) URL validation for outbound fetch (SSRF mitigation)."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


def is_safe_http_url(url: str) -> bool:
    """Return True if *url* may be fetched by the server (scheme, host, resolved IPs).

    Blocks loopback, private, link-local, multicast, and obvious metadata endpoints.
    """
    if not url or not isinstance(url, str):
        return False
    url = url.strip()
    if len(url) > 8192:
        return False
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.hostname
    if not host:
        return False
    host_lower = host.lower()
    if host_lower in {"localhost", "0.0.0.0"}:
        return False
    try:
        addr = ipaddress.ip_address(host)
        return _ip_allowed(addr)
    except ValueError:
        pass
    if host_lower.endswith(".local") or host_lower.endswith(".internal"):
        return False
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError:
        return False
    for info in infos:
        ip_str = info[4][0]
        try:
            addr = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if not _ip_allowed(addr):
            return False
    return True


def _ip_allowed(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if addr.is_private or addr.is_loopback or addr.is_link_local:
        return False
    if addr.is_multicast or addr.is_reserved:
        return False
    if addr.version == 6:
        # Unique local (fc00::/7)
        if addr.packed[0] == 0xFD or addr.packed[0] == 0xFC:
            return False
    return True
