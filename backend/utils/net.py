from fastapi import Request

from config import get_settings


def client_ip(request: Request) -> str:
    """X-Forwarded-For is client-controlled. Only the entries appended by our own proxies
    (counted from the right) are believed; with no configured proxy the header is ignored."""
    peer = request.client.host if request.client else "unknown"
    hops = get_settings().trusted_proxy_hops
    if hops <= 0:
        return peer
    chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    return chain[-hops][:64] if len(chain) >= hops else peer
