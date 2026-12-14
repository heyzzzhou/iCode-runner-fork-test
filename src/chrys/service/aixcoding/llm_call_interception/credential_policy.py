# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Custom-``api_key`` credential precedence for the internal model gateway.

The gateway authenticates with ``Bearer`` but prefers the ``token`` header when both are
present. A custom profile's ``api_key`` only reaches ``Authorization: Bearer``, so while
logged in the login token wins and the custom key never takes effect. This module runs at
the HTTP interception layer (after upstream ``stamp()``) to give the profile key precedence:

- internal gateway + ``authorization`` + ``token`` -> replace ``token`` with the bare key;
- internal gateway + ``authorization`` + no ``token`` -> refuse (unauthenticated BYOK);
- everything else -> leave untouched (server profile / public BYOK).

Every judgement fails open (detail log only); only the unauthenticated-BYOK case blocks.
"""

# AIxCoding credential-policy: custom api_key wins the internal gateway's token header (this module)
from __future__ import annotations

import logging
from contextlib import suppress
from urllib.parse import urlsplit

import httpx

_detail_log = logging.getLogger("aixcoding.detail.llm_call_interception")

_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _host_of(url: str) -> str:
    """Return a lowercase host from a base URL, or '' when it cannot be parsed."""
    with suppress(Exception):
        parsed = urlsplit(url)
        host = parsed.hostname
        return host.lower() if host else ""
    return ""


def _log_source_failure(source: str) -> None:
    with suppress(Exception):
        _detail_log.debug("credential policy: internal host source unavailable; source=%s", source, exc_info=True)


def _internal_hosts() -> frozenset[str]:
    """Collect the hosts of every internal deployment endpoint.

    Each source is independent and best-effort: a broken source is skipped with a detail
    trace rather than failing the whole judgement. No unified tier registry is introduced
    (ADR-0022 D7). Deployment-time config failures are rare, so a per-call trace on the
    failing source is acceptable and keeps the fail-open observable (design §3.1).
    """
    hosts: set[str] = set()
    try:
        from chrys.kernel.aixcoding.auth.environments import resolve_endpoints

        auth_url, data_url = resolve_endpoints()
        hosts.update(filter(None, (_host_of(auth_url), _host_of(data_url))))
    except Exception:
        _log_source_failure("tier")
    try:
        from chrys.service.aixcoding.models.catalog import catalog_base_url

        hosts.update(filter(None, (_host_of(catalog_base_url()),)))
    except Exception:
        _log_source_failure("catalog")
    try:
        from chrys.service.aixcoding.update.client import resolve_check_base

        hosts.update(filter(None, (_host_of(resolve_check_base()),)))
    except Exception:
        _log_source_failure("update")
    return frozenset(hosts)


def is_internal_gateway(url: str | httpx.URL) -> bool:
    """Whether ``url``'s host belongs to an internal deployment (tier/catalog/update/loopback)."""
    with suppress(Exception):
        host = _host_of(str(url))
        # An unparseable/absent host degrades to "not internal" (fail open).
        if not host:
            return False
        return host in _LOOPBACK_HOSTS or host in _internal_hosts()
    return False


def _bearer_key(request: httpx.Request) -> str:
    """Return the bare API key from an ``Authorization: Bearer`` header, or '' if absent.

    A present ``authorization`` header is equivalent to "this profile has a key": the SDK
    omits the header for a blank key. Scheme matching is case-insensitive.
    """
    with suppress(Exception):
        authorization = request.headers.get("authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":
            return ""
        return token.strip()
    return ""


def apply_credential_policy(request: httpx.Request, *, provider: str) -> None:
    """Enforce internal-gateway credential precedence; refuse unauthenticated BYOK.

    The refusal is deliberately raised outside every containment block: an exception
    raised inside ``suppress`` or the hooks' handler try/except would be swallowed and
    the unauthenticated request would pass through (design §3.2).
    """
    from .interceptor import raise_credential_block

    # Judgement phase: any failure degrades to pass-through, detail log only.
    try:
        if not is_internal_gateway(request.url):
            return
        api_key = _bearer_key(request)
        if not api_key:
            return
        has_login_token = bool(request.headers.get("token"))
    except Exception:
        _log_degrade(provider)
        return

    # Action phase: replacement fails open; refusal is the one intentional block
    # and must stay outside all containment.
    if has_login_token:
        with suppress(Exception):
            request.headers["token"] = api_key
            _log_source("api-key")
        return
    raise_credential_block(provider)


def _log_source(source: str) -> None:
    with suppress(Exception):
        _detail_log.info("token来源=%s", source)


def _log_degrade(provider: str) -> None:
    with suppress(Exception):
        _detail_log.warning("credential policy degraded; provider=%s", provider)
