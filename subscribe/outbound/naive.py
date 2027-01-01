# -*- coding: utf-8 -*-

from __future__ import annotations

import urllib.parse

import utils
from outbound.base import OutboundVerifier, VerifyContext
from outbound.common import QuotedStr

NAIVE_SCHEMES = ("naive+https", "naive+quic", "naive")


class NaiveVerifier(OutboundVerifier):
    type_name = "naive"
    mihomo_only = True

    def verify_fields(self, item: dict[str, object], ctx: VerifyContext) -> bool:
        # Only the encrypted transports are in scope (owner decision,
        # 2026-12-28): https (HTTP/2 CONNECT over TLS) or quic (HTTP/3).
        # Plain http is cleartext and rejected; absent means https.
        protocol = utils.trim(str(item.get("protocol") or "https")).lower()
        if protocol not in ("https", "quic"):
            return False
        item["protocol"] = protocol
        for field in ("username", "password"):
            value = item.get(field)
            if not value:
                return False
            if not isinstance(value, str) and not utils.is_number(value):
                return False
            item[field] = QuotedStr(value) if utils.is_number(value) else utils.trim(value)
            if not str(item[field]):
                return False
        return True

    def auth_field(self, item: dict[str, object]) -> str | None:
        return None

    def duplicate_key(self, item: dict[str, object]) -> tuple[str, object]:
        return (self.type_name, str(item.get("username", "")), str(item.get("protocol", "https")))


def parse_naive_uri(link: str) -> dict[str, object] | None:
    """Parse a NaiveProxy share link into a mihomo proxy dict.

    Forms: naive+https://user:pass@host[:port]#name,
    naive+quic://... (HTTP/3), naive://... (read as https).
    subconverter does not know these schemes, so they are parsed natively.
    """
    text = utils.trim(link)
    scheme, sep, rest = text.partition("://")
    if not sep or scheme.lower() not in NAIVE_SCHEMES:
        return None
    protocol = "quic" if scheme.lower() == "naive+quic" else "https"
    try:
        parsed = urllib.parse.urlsplit(f"//{rest}")
        host = parsed.hostname or ""
        port = parsed.port or 443
        username = urllib.parse.unquote(parsed.username or "")
        password = urllib.parse.unquote(parsed.password or "")
    except ValueError:
        return None
    if not host or not username or not password:
        return None
    name = urllib.parse.unquote(parsed.fragment or "") or f"naive-{host}"
    node: dict[str, object] = {
        "name": name,
        "type": "naive",
        "server": host,
        "port": port,
        "username": username,
        "password": password,
        "protocol": protocol,
    }
    query = urllib.parse.parse_qs(parsed.query)
    sni = (query.get("sni") or query.get("peer") or [""])[0]
    if sni:
        node["sni"] = sni
    return node
