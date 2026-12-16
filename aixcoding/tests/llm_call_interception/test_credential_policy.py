# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Credential precedence at the HTTP interception layer (AIxCoding credential-policy)."""

from __future__ import annotations

import logging

import httpx
import pytest

from chrys.service.aixcoding.llm_call_interception import Block, credential_policy
from chrys.service.aixcoding.llm_call_interception.credential_policy import (
    _bearer_key,
    apply_credential_policy,
    is_internal_gateway,
)
from chrys.service.aixcoding.llm_call_interception.hooks import build_http_hooks
from chrys.service.aixcoding.llm_call_interception.interceptor import set_http_policy

_INTERNAL = "http://gateway.internal:8080/csas"
_PUBLIC = "https://api.public.example/v1"

# Captured at import time, before the autouse fixture pins the host source.
_REAL_INTERNAL_HOSTS = credential_policy._internal_hosts


@pytest.fixture(autouse=True)
def _pin_internal_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make gateway.internal deterministically internal without touching tier config."""
    monkeypatch.setattr(credential_policy, "_internal_hosts", lambda: frozenset({"gateway.internal"}))


# --- is_internal_gateway ---------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://gateway.internal:8080/csas",
        "http://localhost:11434/v1",
        "http://127.0.0.1:8000/v1",
        "http://[::1]:8000/v1",
        "HTTP://GATEWAY.INTERNAL/v1",
    ],
)
def test_internal_hosts_recognized(url: str) -> None:
    assert is_internal_gateway(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "https://api.public.example/v1",
        "http://not-a-host",
        "",
        "not a url",
    ],
)
def test_external_and_unparseable_urls_are_not_internal(url: str) -> None:
    assert is_internal_gateway(url) is False


def test_loopback_and_tier_sources_are_combined(monkeypatch: pytest.MonkeyPatch) -> None:
    """All four internal sources (tier auth/data, catalog, update) feed the judgement."""
    monkeypatch.setattr(
        credential_policy,
        "_internal_hosts",
        lambda: frozenset({"auth.host", "data.host", "catalog.host", "update.host"}),
    )
    for host in ("auth.host", "data.host", "catalog.host", "update.host"):
        assert is_internal_gateway(f"https://{host}/x") is True


def test_broken_internal_host_source_degrades_to_not_internal(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> frozenset[str]:
        raise RuntimeError("config unavailable")

    monkeypatch.setattr(credential_policy, "_internal_hosts", broken)
    assert is_internal_gateway("https://api.public.example/v1") is False


def test_real_internal_host_sources_feed_the_judgement(monkeypatch: pytest.MonkeyPatch) -> None:
    """Behavior anchor: the real tier/catalog/update access points are actually consulted.

    Undo the autouse pin and drive the three source functions (not the symbol under test)
    so upstream drift in any source is detectable.
    """
    import chrys.kernel.aixcoding.auth.environments as environments
    import chrys.service.aixcoding.models.catalog as catalog
    import chrys.service.aixcoding.update.client as update_client

    monkeypatch.setattr(credential_policy, "_internal_hosts", _REAL_INTERNAL_HOSTS)
    monkeypatch.setattr(
        environments, "resolve_endpoints", lambda: ("https://auth.x.internal", "https://data.x.internal")
    )
    monkeypatch.setattr(catalog, "catalog_base_url", lambda: "https://catalog.x.internal")
    monkeypatch.setattr(update_client, "resolve_check_base", lambda: "https://update.x.internal")

    for host in ("auth.x.internal", "data.x.internal", "catalog.x.internal", "update.x.internal"):
        assert is_internal_gateway(f"https://{host}/v1") is True
    assert is_internal_gateway("https://api.public.example/v1") is False


def test_internal_host_source_failure_leaves_detail_trace(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import chrys.service.aixcoding.models.catalog as catalog

    def broken() -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(credential_policy, "_internal_hosts", _REAL_INTERNAL_HOSTS)
    monkeypatch.setattr(catalog, "catalog_base_url", broken)
    caplog.set_level(logging.DEBUG, logger="aixcoding.detail.llm_call_interception")

    credential_policy._internal_hosts()

    assert "internal host source unavailable" in caplog.text
    assert "source=catalog" in caplog.text


# --- _bearer_key -----------------------------------------------------------


@pytest.mark.parametrize(
    ("authorization", "expected"),
    [
        ("Bearer abc123", "abc123"),
        ("bearer abc123", "abc123"),
        ("BEARER   abc123  ", "abc123"),
        ("Basic abc123", ""),
        ("Bearer", ""),
        ("", ""),
    ],
)
def test_bearer_key_extracts_bare_value(authorization: str, expected: str) -> None:
    request = httpx.Request("POST", _INTERNAL, headers={"authorization": authorization})
    assert _bearer_key(request) == expected


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"x-api-key": "anthropic-key"}, "anthropic-key"),
        ({"x-api-key": "  anthropic-key  "}, "anthropic-key"),
        ({"authorization": "Bearer bearer-key", "x-api-key": "anthropic-key"}, "bearer-key"),
        ({"authorization": "Basic abc123", "x-api-key": "anthropic-key"}, ""),
        ({"x-api-key": ""}, ""),
    ],
)
def test_api_key_header_extracts_anthropic_bare_key(headers: dict[str, str], expected: str) -> None:
    request = httpx.Request("POST", _INTERNAL, headers=headers)
    assert _bearer_key(request) == expected


# --- apply_credential_policy: decision matrix ------------------------------


def test_internal_logged_in_key_replaces_token_and_keeps_authorization() -> None:
    request = httpx.Request("POST", _INTERNAL, headers={"authorization": "Bearer custom-key", "token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "custom-key"
    assert request.headers["authorization"] == "Bearer custom-key"


def test_internal_no_login_key_sets_token_and_does_not_block() -> None:
    """Custom api_key applies without a login token and is never refused."""
    request = httpx.Request("POST", _INTERNAL, headers={"authorization": "Bearer custom-key"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "custom-key"
    assert request.headers["authorization"] == "Bearer custom-key"


def test_internal_server_profile_login_token_left_untouched() -> None:
    """No authorization header means server-issued profile; login token stays as-is."""
    request = httpx.Request("POST", _INTERNAL, headers={"token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "login-token"


def test_internal_anthropic_x_api_key_replaces_token() -> None:
    """Anthropic SDK sends api_key as bare x-api-key, not Authorization: Bearer."""
    request = httpx.Request("POST", _INTERNAL, headers={"x-api-key": "custom-key", "token": "login-token"})
    apply_credential_policy(request, provider="anthropic")
    assert request.headers["token"] == "custom-key"
    assert request.headers["x-api-key"] == "custom-key"
    assert "authorization" not in request.headers


def test_internal_anthropic_no_login_x_api_key_sets_token() -> None:
    request = httpx.Request("POST", _INTERNAL, headers={"x-api-key": "custom-key"})
    apply_credential_policy(request, provider="anthropic")
    assert request.headers["token"] == "custom-key"
    assert request.headers["x-api-key"] == "custom-key"


def test_internal_anthropic_without_key_leaves_login_token() -> None:
    request = httpx.Request("POST", _INTERNAL, headers={"token": "login-token"})
    apply_credential_policy(request, provider="anthropic")
    assert request.headers["token"] == "login-token"


def test_public_anthropic_x_api_key_is_not_rewritten() -> None:
    request = httpx.Request("POST", _PUBLIC, headers={"x-api-key": "byok-key"})
    apply_credential_policy(request, provider="anthropic")
    assert "token" not in request.headers
    assert request.headers["x-api-key"] == "byok-key"


def test_static_extra_headers_token_is_replaced_by_custom_api_key() -> None:
    """T8: a static token from chat_options.extra_headers still yields to the custom key."""
    request = httpx.Request(
        "POST",
        _INTERNAL,
        headers={"authorization": "Bearer custom-key", "token": "static-extra-header-token"},
    )
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "custom-key"
    assert request.headers["authorization"] == "Bearer custom-key"


def test_internal_no_headers_left_untouched() -> None:
    request = httpx.Request("POST", _INTERNAL)
    apply_credential_policy(request, provider="openai")
    assert "token" not in request.headers
    assert "authorization" not in request.headers


def test_public_byok_without_login_is_not_blocked() -> None:
    request = httpx.Request("POST", _PUBLIC, headers={"authorization": "Bearer byok-key"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["authorization"] == "Bearer byok-key"
    assert "token" not in request.headers


def test_public_with_login_token_is_not_rewritten() -> None:
    request = httpx.Request("POST", _PUBLIC, headers={"authorization": "Bearer byok-key", "token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "login-token"


# --- api_key placeholders --------------------------------------------------


def test_env_placeholder_api_key_is_resolved_then_installed_into_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """``{{ENV_VAR}}`` api_key resolves upstream; the hook only swaps the resolved bare key."""
    from chrys.service.llm.clients import _resolve_profile_api_key
    from chrys.service.profiles.models.schema import ModelProfile

    monkeypatch.setenv("CHRYS_TEST_GATEWAY_KEY", "sk-env-placeholder-123")
    profile = ModelProfile(
        id="custom-gateway",
        name="Custom Gateway",
        provider="openai",
        model_id="m",
        api_key="{{CHRYS_TEST_GATEWAY_KEY}}",
    )
    key = _resolve_profile_api_key(profile)
    assert key == "sk-env-placeholder-123"

    request = httpx.Request("POST", _INTERNAL, headers={"authorization": f"Bearer {key}", "token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == "sk-env-placeholder-123"
    assert not request.headers["token"].startswith("Bearer ")
    assert request.headers["authorization"] == "Bearer sk-env-placeholder-123"


def test_command_placeholder_api_key_handle_passes_through_bare() -> None:
    """``{{!command}}`` resolves to a handle here; CommandCredentialAuth swaps the token below the hook.

    No command runs in this test: the point is that whatever credential string the swap leaves in
    ``Authorization`` arrives at the hook, which inserts it into ``token`` bare like any other key.
    """
    from chrys.service.llm.clients import _resolve_profile_api_key
    from chrys.service.profiles.models.schema import ModelProfile

    profile = ModelProfile(
        id="custom-gateway",
        name="Custom Gateway",
        provider="openai",
        model_id="m",
        api_key="{{!printf cmd-key}}",
    )
    key = _resolve_profile_api_key(profile)
    assert key.startswith("chrys-cmd-")

    request = httpx.Request("POST", _INTERNAL, headers={"authorization": f"Bearer {key}", "token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert request.headers["token"] == key
    assert request.headers["authorization"] == f"Bearer {key}"


# --- fail-open -------------------------------------------------------------


def test_broken_judgement_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> bool:
        raise RuntimeError("config unavailable")

    monkeypatch.setattr(credential_policy, "is_internal_gateway", broken)
    request = httpx.Request("POST", _INTERNAL, headers={"authorization": "Bearer custom-key"})
    apply_credential_policy(request, provider="openai")  # no raise
    assert "token" not in request.headers


def test_token_replacement_failure_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure while writing the header must not break the model call."""

    class BrokenHeaders(dict):
        def __setitem__(self, key: str, value: str) -> None:
            raise RuntimeError("headers unavailable")

    request = httpx.Request("POST", _INTERNAL, headers={"authorization": "Bearer custom-key", "token": "login-token"})
    broken = BrokenHeaders(request.headers)
    monkeypatch.setattr(request, "headers", broken)
    apply_credential_policy(request, provider="openai")  # no raise


# --- observability ---------------------------------------------------------


def test_source_log_never_records_the_credential_value(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="aixcoding.detail.llm_call_interception")
    request = httpx.Request("POST", _INTERNAL, headers={"authorization": "Bearer super-secret", "token": "login-token"})
    apply_credential_policy(request, provider="openai")
    assert "token来源=api-key" in caplog.text
    assert "super-secret" not in caplog.text
    assert "login-token" not in caplog.text


# --- hook integration ------------------------------------------------------


async def test_hook_replaces_token_before_transport() -> None:
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post(
            _INTERNAL,
            headers={"authorization": "Bearer custom-key", "token": "login-token"},
            json={"model": "model-test"},
        )
    assert seen[0]["token"] == "custom-key"
    assert seen[0]["authorization"] == "Bearer custom-key"


async def test_hook_unauthenticated_custom_key_reaches_transport_with_token() -> None:
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post(
            _INTERNAL,
            headers={"authorization": "Bearer custom-key"},
            json={"model": "model-test"},
        )
    assert seen[0]["token"] == "custom-key"
    assert seen[0]["authorization"] == "Bearer custom-key"


async def test_hook_public_byok_passes_through() -> None:
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post(
            _PUBLIC,
            headers={"authorization": "Bearer byok-key"},
            json={"model": "model-test"},
        )
    assert seen[0]["authorization"] == "Bearer byok-key"
    assert "token" not in seen[0]


async def test_hook_with_policy_still_installs_custom_key_into_token() -> None:
    class NoopPolicy:
        async def before_request(self, context, headers, body):
            return None

    set_http_policy(NoopPolicy())
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post(
            _INTERNAL,
            headers={"authorization": "Bearer custom-key"},
            json={"model": "model-test"},
        )
    assert seen[0]["token"] == "custom-key"


async def test_hook_anthropic_x_api_key_reaches_transport_with_token() -> None:
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="anthropic", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post(
            _INTERNAL,
            headers={"x-api-key": "custom-key", "token": "login-token"},
            json={"model": "model-test"},
        )
    assert seen[0]["token"] == "custom-key"
    assert seen[0]["x-api-key"] == "custom-key"
    assert "authorization" not in seen[0]


async def test_hook_existing_block_policy_still_blocks_with_credential_policy() -> None:
    """H5: the credential rewrite must not weaken an existing Block policy."""

    class BlockPolicy:
        async def before_request(self, context, headers, body):
            return Block("blocked by policy")

    set_http_policy(BlockPolicy())
    reached = 0

    async def handle(request: httpx.Request) -> httpx.Response:
        nonlocal reached
        reached += 1
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        with pytest.raises(Exception) as caught:
            await client.post(
                _INTERNAL,
                headers={"authorization": "Bearer custom-key", "token": "login-token"},
                json={"model": "model-test"},
            )
    assert reached == 0
    assert "AIxCoding blocked the model HTTP call." in str(caught.value)
