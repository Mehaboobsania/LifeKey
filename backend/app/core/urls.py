"""Phone-reachable URL helpers for emergency QR codes and links.

A phone that scans a QR code cannot reach the PC's ``http://localhost:3000``:
``localhost`` on the phone means the phone itself. This module picks a URL
that other devices can actually open:

  1. ``PUBLIC_BASE_URL`` (explicit LAN IP or tunnel/public URL) when configured;
  2. the request's own origin when it is not a loopback address;
  3. this machine's LAN IPv4 address with the frontend port (same Wi-Fi);
  4. the configured ``FRONTEND_URL`` / request origin as an honest fallback.

No network requests are made. If no non-loopback address exists the caller
still gets a URL, and the capability report says phones cannot reach it.
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

from fastapi import Request

from app.core.config import settings


def _clean_base(url: str | None) -> str:
    value = (url or "").strip().rstrip("/")
    if value and "://" not in value:
        value = "http://" + value
    return value


def is_loopback_host(host: str | None) -> bool:
    host = (host or "").strip().strip("[]").lower()
    if not host:
        return True
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_loopback_url(url: str | None) -> bool:
    try:
        return is_loopback_host(urlsplit(_clean_base(url)).hostname)
    except Exception:
        return True


def _frontend_port() -> int:
    try:
        parsed = urlsplit(_clean_base(settings.FRONTEND_URL))
        if parsed.port:
            return parsed.port
        if parsed.scheme == "https":
            return 443
        if parsed.scheme == "http":
            return 80
    except Exception:
        pass
    return 3000


def lan_ipv4_addresses() -> list[str]:
    """Best-effort list of LAN IPv4 addresses this machine can be reached on.

    The default-route source address is tried first (usually the Wi-Fi/Ethernet
    adapter), then hostname resolution. Loopback, link-local and unspecified
    addresses are excluded. No packets are sent by the UDP connect trick.
    """
    found: list[str] = []

    def _add(ip: str) -> None:
        ip = (ip or "").strip()
        if not ip or ip in found:
            return
        try:
            parsed = ipaddress.ip_address(ip)
        except ValueError:
            return
        if parsed.version != 4 or parsed.is_loopback or parsed.is_link_local or parsed.is_unspecified:
            return
        found.append(ip)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.2)
            sock.connect(("8.8.8.8", 80))
            _add(sock.getsockname()[0])
    except Exception:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            try:
                _add(info[4][0])
            except Exception:
                continue
    except Exception:
        pass

    def _rank(ip: str) -> tuple[int, str]:
        if ip.startswith("192.168."):
            group = 0
        elif ip.startswith("10."):
            group = 1
        elif ipaddress.ip_address(ip).is_private:
            group = 2
        else:
            group = 3
        return (group, ip)

    # Keep the default-route address first, then prefer common home/office LAN ranges.
    if len(found) <= 1:
        return found
    first, rest = found[0], sorted(found[1:], key=_rank)
    return [first] + rest


def local_lan_base_urls() -> list[str]:
    port = _frontend_port()
    return [f"http://{ip}:{port}" for ip in lan_ipv4_addresses()]


def configured_public_base_url() -> str:
    return _clean_base(settings.PUBLIC_BASE_URL)


def effective_frontend_url() -> str:
    """Server-side frontend base URL for links in emails/notifications.

    Prefers PUBLIC_BASE_URL, then a non-loopback FRONTEND_URL, then the LAN
    address, then the configured FRONTEND_URL as an honest fallback.
    """
    configured = configured_public_base_url()
    if configured:
        return configured
    frontend = _clean_base(settings.FRONTEND_URL) or "http://localhost:3000"
    if not is_loopback_url(frontend):
        return frontend
    lan = local_lan_base_urls()
    if lan:
        return lan[0]
    return frontend


def request_origin(request: Request | None) -> str:
    if request is None:
        return ""
    headers = request.headers
    proto = (headers.get("x-forwarded-proto") or "").split(",")[0].strip()
    host = (headers.get("x-forwarded-host") or "").split(",")[0].strip()
    if not host:
        host = headers.get("host") or request.url.netloc
    scheme = proto or request.url.scheme or "http"
    if not host:
        return ""
    return _clean_base(f"{scheme}://{host}")


def public_url_candidates(request: Request | None = None) -> list[str]:
    """Phone-reachable base URL options, best first (non-loopback only when possible)."""
    options: list[str] = []

    def _add(url: str) -> None:
        url = _clean_base(url)
        if url and url not in options:
            options.append(url)

    configured = configured_public_base_url()
    if configured:
        _add(configured)
    origin = request_origin(request)
    if origin and not is_loopback_url(origin):
        _add(origin)
    for lan in local_lan_base_urls():
        _add(lan)
    if not options:
        for candidate in (origin, _clean_base(settings.FRONTEND_URL)):
            if candidate:
                _add(candidate)
    return options


def public_base_url(request: Request | None = None) -> str:
    candidates = public_url_candidates(request)
    return candidates[0] if candidates else "http://localhost:3000"


def public_url_status(request: Request | None = None) -> dict:
    """Honest report for the settings page: can a phone open this address?"""
    configured = configured_public_base_url()
    origin = request_origin(request)
    lan = local_lan_base_urls()
    candidates = public_url_candidates(request)
    base = candidates[0] if candidates else "http://localhost:3000"
    if configured:
        reachable_via = "PUBLIC_BASE_URL"
        detail = (
            f"Phone links and QR codes use the configured PUBLIC_BASE_URL ({configured}). "
            "Keep that address reachable whenever the QR is used (update it if this PC's "
            "LAN IP changes or if a tunnel stops)."
        )
    elif origin and not is_loopback_url(origin):
        reachable_via = "page origin"
        detail = (
            f"Phone links and QR codes use the address this page was opened with ({origin}). "
            "This is reachable from other devices if the network/firewall allows it."
        )
    elif lan:
        reachable_via = "LAN address"
        port = _frontend_port()
        detail = (
            f"Phone links and QR codes use this computer's LAN address ({lan[0]}). "
            f"A phone on the same Wi-Fi can open it; allow inbound TCP {port} in Windows Firewall "
            "(see scripts/allow-lan-firewall.ps1) and keep both servers running. "
            "For access from other networks, set PUBLIC_BASE_URL to a tunnel/public URL."
        )
    else:
        reachable_via = "loopback only"
        detail = (
            "Only localhost is available, so a phone cannot open the QR/link. "
            "Set PUBLIC_BASE_URL to a LAN address (http://<this-pc-ip>:3000) or a tunnel URL."
        )
    return {
        "status": "real_local" if reachable_via != "loopback only" else "unavailable",
        "base_url": base,
        "configured": configured,
        "request_origin": origin or None,
        "lan_urls": lan,
        "candidates": candidates,
        "reachable_via": reachable_via,
        "phone_reachable": reachable_via != "loopback only",
        "detail": detail,
        "remediation": (
            "Set PUBLIC_BASE_URL=http://<this-pc-lan-ip>:3000 (same Wi-Fi) or a tunnel URL in .env, "
            "restart the backend, and allow inbound TCP 3000 in Windows Firewall if needed."
        ) if reachable_via == "loopback only" else None,
    }
