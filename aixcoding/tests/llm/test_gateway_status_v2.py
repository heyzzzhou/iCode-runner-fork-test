# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the 8-digit gateway codes (llm-status-code-v2).

Every assertion drives production code: the real code table, the real
translator, the real out-of-band observer, the real carrier and the real
``failure_fields``. Only the *inputs* are constructed (a bare exception carrying
the body/headers the SDK would have), because the SDK's own raise path is already
anchored by the v1 test file.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from chrys.app.acp.errors import failure_fields
from chrys.foundation.errors import classify_error, failure_facts
from chrys.foundation.models.failures import FailureFacts
from chrys.foundation.trajectory.context import (
    TRAJECTORY_EXCHANGE_KWARG,
    ExchangeTrace,
    TrajectoryContext,
    main_actor,
)
from chrys.foundation.trajectory.envelope import ActorRole
from chrys.foundation.trajectory.event_types import EventType, ExchangeOutcome
from chrys.kernel import (
    ChatResponse,
    ChatResponseUpdate,
    Content,
    Message,
    ResponseStream,
    internal_side_call_scope,
)
from chrys.service.aixcoding.gateway_status import (
    CARRIER_ATTRIBUTE,
    GatewayFailure,
    append_unified_code,
    attach_outband_failure,
    read,
    retryable_rejection,
    translate_gateway_failure,
)
from chrys.service.aixcoding.gateway_status.codes import (
    KNOWN_ERR_CODES,
    is_gateway_code,
    is_unknown_unified_code,
    unified_code_of,
    verdict_for,
)
from chrys.service.aixcoding.gateway_status.outband import OutbandGatewayObserver, header_code
from chrys.service.llm.observer import WireCallObserver
from chrys.service.llm.wire_client import WireClient


class _Bare(Exception):
    """A provider-shaped failure: the SDK exception's fields, nothing else."""

    def __init__(self, body: Any = None, *, status: int | None = None, headers: Any = None) -> None:
        super().__init__("gateway said no")
        if body is not None:
            self.body = body
        if status is not None:
            self.status_code = status
        if headers is not None:
            self.response = httpx.Response(status or 500, headers=headers, request=httpx.Request("POST", "http://x/"))


def _api_status_error(code: str, status: int, trace_id: str) -> BaseException:
    """A real SDK status failure carrying the gateway's header and contract-A body."""
    from openai import APIStatusError

    from chrys.foundation.errors.route import ROUTE_EXTENSION_KEY, RouteFacts, origin_of

    body = {
        "success": False,
        "code": status,
        "message": "gateway said no",
        "error": {"code": code, "message": "gateway said no", "traceId": trace_id},
    }
    request = httpx.Request("POST", "http://llm.test/v1/chat/completions")
    target = origin_of(str(request.url))
    assert target is not None
    # The LLM HTTP client stamps this route before the SDK raises; facts require
    # it to distinguish a model-service status from another client's HTTP error.
    request.extensions[ROUTE_EXTENSION_KEY] = RouteFacts(target, None, first_hop_reached=True)
    response = httpx.Response(status, headers={"x-csas-status-code": code}, request=request, json=body)
    return APIStatusError("gateway said no", response=response, body=body)


class _Context:
    """The HTTP policy's call context, with only the fields the observer logs."""

    provider = "openai"
    model = "m"
    request_attempt_id = "attempt-1"


# Kept independent of the production table: deleting a required row from both the
# implementation and a copied test parameter list must not make the suite green.
_AUTHORITATIVE_CODES = {
    "S00RA001",
    "S00RA002",
    "S00RA003",
    "S00RA004",
    "S00QB005",
    "S00QB007",
    "S00QB008",
    "S00QB009",
    "S00QB010",
    "S00QB012",
    "S00QB013",
    "S00QB999",
    "S00RP001",
    "S00RP002",
    "S00RP003",
    "S00RP004",
    "S00RP005",
    "S00QQ001",
    "S00QQ002",
    "S00QQ003",
    "S00QQ004",
    "S00QQ005",
    "S00QQ006",
    "S00QQ007",
    "S00QQ008",
    "S00UP001",
    "S00UP002",
    "S00UP003",
    "S00UP004",
}
_COMPATIBILITY_CODES = {
    "S00QB001",
    "S00QB002",
    "S00QB003",
    "S00QB004",
    "S00QB006",
    "S00QB011",
    "S00QA001",
    "S00QA002",
    "S00QA003",
    "S00QA004",
    "S00QP001",
    "S00QP002",
    "S00QP003",
    "S00QP004",
    "S00QP005",
}


# --- T1/T2/T3: the code table -------------------------------------------------


@pytest.mark.parametrize(
    ("code", "legacy", "status", "kind", "retryable"),
    [
        ("S00RA001", "INVALID_REQUEST", 422, "request_rejected", False),
        ("S00RA002", "", 422, "request_rejected", False),
        ("S00RA003", "", 422, "request_rejected", False),
        ("S00RA004", "INVALID_MODEL", 404, "request_rejected", False),
        ("S00QB005", "EMITTER_TIMEOUT", 408, "request_rejected", True),
        ("S00QB007", "CLIENT_STOP", 418, "request_rejected", False),
        ("S00QB008", "NETWORK_ERROR", 499, "connection_lost", True),
        ("S00QB009", "CANCEL_FAILED", 500, "server_error", True),
        ("S00QB010", "MSG_SYSTEM_EXCEPTION_TIMEOUT", 408, "request_rejected", True),
        ("S00QB012", "", 429, "rate_limited", True),
        ("S00QB013", "", 429, "rate_limited", True),
        ("S00QB999", "MSG_BIZ_EXCEPTION_PREFIX", 500, "server_error", True),
        ("S00UP001", "UPSTREAM_TIMEOUT", 408, "request_rejected", True),
        ("S00UP002", "UPSTREAM_ERROR", 502, "server_error", True),
        ("S00UP003", "UPSTREAM_STREAM_TIMEOUT", 408, "request_rejected", True),
        ("S00UP004", "UPSTREAM_STREAM_ERROR", 502, "server_error", True),
        ("S00RP001", "MODEL_PERMISSION_DENIED", 403, "auth_failed", False),
        ("S00RP002", "URL_PERMISSION_DENIED", 403, "auth_failed", False),
        ("S00RP003", "MODEL_TIME_WINDOW_VIOLATION", 403, "auth_failed", False),
        ("S00RP004", "BLACKLIST_REJECT", 403, "auth_failed", False),
        ("S00RP005", "API_ACCESS_DENIED", 403, "auth_failed", False),
        ("S00QQ001", "QUEUE_FULL", 429, "rate_limited", True),
        ("S00QQ002", "QUEUE_TIMEOUT", 408, "request_rejected", True),
        ("S00QQ003", "QUEUE_DUPLICATE", 409, "request_rejected", True),
        ("S00QQ004", "QUEUE_CANCELLED", 409, "request_rejected", False),
        ("S00QQ005", "QUEUE_CONTINUATION_ERROR", 502, "server_error", True),
        ("S00QQ006", "REQUEST_ALREADY_RUNNING", 409, "request_rejected", True),
        ("S00QQ007", "REQUEST_NOT_FOUND", 404, "request_rejected", True),
        ("S00QQ008", "INVALID_REQUEST", 400, "request_rejected", True),
        # Superseded QB codes remain accepted aliases; their input code is preserved.
        ("S00QB001", "UPSTREAM_TIMEOUT", 408, "request_rejected", True),
        ("S00QB002", "UPSTREAM_ERROR", 502, "server_error", True),
        ("S00QB003", "UPSTREAM_STREAM_TIMEOUT", 408, "request_rejected", True),
        ("S00QB004", "UPSTREAM_STREAM_ERROR", 502, "server_error", True),
        ("S00QB006", "MODEL_TIME_OUT", 408, "request_rejected", True),
        ("S00QB011", "MSG_BIZ_EXCEPTION_PREFIX", 500, "server_error", True),
        # QA/QP remain accepted compatibility aliases; the actual input code is preserved.
        ("S00QA001", "INVALID_REQUEST", 422, "request_rejected", True),
        ("S00QA002", "", 422, "request_rejected", True),
        ("S00QA003", "", 422, "request_rejected", True),
        ("S00QA004", "INVALID_MODEL", 404, "request_rejected", True),
        ("S00QP001", "MODEL_PERMISSION_DENIED", 403, "auth_failed", True),
        ("S00QP002", "URL_PERMISSION_DENIED", 403, "auth_failed", True),
        ("S00QP003", "MODEL_TIME_WINDOW_VIOLATION", 403, "auth_failed", True),
        ("S00QP004", "BLACKLIST_REJECT", 403, "auth_failed", True),
        ("S00QP005", "API_ACCESS_DENIED", 403, "auth_failed", True),
    ],
)
def test_unified_codes_map_to_legacy_verdicts(code: str, legacy: str, status: int, kind: str, retryable: bool) -> None:
    verdict = verdict_for(code, None)
    assert verdict.unified_code == code
    assert verdict.err_code == legacy
    assert verdict.status == status
    assert str(verdict.kind) == kind
    assert verdict.retryable is retryable


def test_authoritative_codebook_codes_are_registered() -> None:
    """The independently enumerated authority must exist, not merely parse as an S00 code."""
    assert {"S00UP001", "S00UP002", "S00UP003", "S00UP004", "S00QB999"} <= _AUTHORITATIVE_CODES
    assert _AUTHORITATIVE_CODES <= KNOWN_ERR_CODES
    assert {code for code in _AUTHORITATIVE_CODES if is_unknown_unified_code(code)} == set()


def test_known_unified_code_table_matches_the_independent_codebook() -> None:
    actual = {code for code in KNOWN_ERR_CODES if code.startswith("S00")}
    assert actual == _AUTHORITATIVE_CODES | _COMPATIBILITY_CODES


@pytest.mark.parametrize(
    ("alias", "canonical", "legacy", "status", "kind"),
    [
        ("S00QB001", "S00UP001", "UPSTREAM_TIMEOUT", 408, "request_rejected"),
        ("S00QB002", "S00UP002", "UPSTREAM_ERROR", 502, "server_error"),
        ("S00QB003", "S00UP003", "UPSTREAM_STREAM_TIMEOUT", 408, "request_rejected"),
        ("S00QB004", "S00UP004", "UPSTREAM_STREAM_ERROR", 502, "server_error"),
        ("S00QB006", "S00QB006", "MODEL_TIME_OUT", 408, "request_rejected"),
        ("S00QB011", "S00QB999", "MSG_BIZ_EXCEPTION_PREFIX", 500, "server_error"),
    ],
)
def test_superseded_qb_codes_remain_compatibility_aliases(
    alias: str, canonical: str, legacy: str, status: int, kind: str
) -> None:
    alias_verdict = verdict_for(alias, None)
    canonical_verdict = verdict_for(canonical, None)

    assert (alias_verdict.unified_code, alias_verdict.err_code, alias_verdict.status) == (alias, legacy, status)
    assert (str(alias_verdict.kind), alias_verdict.retryable) == (kind, True)
    assert (canonical_verdict.unified_code, canonical_verdict.err_code, canonical_verdict.status) == (
        canonical,
        legacy,
        status,
    )
    assert (str(canonical_verdict.kind), canonical_verdict.retryable) == (kind, True)
    assert unified_code_of(legacy) == canonical


def test_shared_legacy_name_keeps_first_reverse_mapping() -> None:
    assert unified_code_of("INVALID_REQUEST") == "S00RA001"


def test_transparent_prefixes() -> None:
    um = verdict_for("S00UM1001", None)
    assert (um.status, str(um.kind), um.retryable, um.err_code) == (502, "server_error", True, "STREAM_DATA_ERROR")
    un_timeout = verdict_for("S00UN504", None)
    assert (un_timeout.status, str(un_timeout.kind), un_timeout.retryable, un_timeout.err_code) == (
        408,
        "request_rejected",
        True,
        "STREAM_GATEWAY_TIMEOUT",
    )
    un_error = verdict_for("S00UN502", None)
    assert (un_error.status, str(un_error.kind), un_error.err_code) == (502, "server_error", "STREAM_DATA_ERROR")


@pytest.mark.parametrize(
    ("code", "status", "kind", "retryable"),
    [
        ("S00RZ999", 502, "server_error", False),
        ("S00QA099", 403, "auth_failed", True),
        ("S00QQ099", 408, "request_rejected", True),
    ],
)
def test_unknown_unified_code_degrades_to_status(code: str, status: int, kind: str, retryable: bool) -> None:
    verdict = verdict_for(code, status)
    assert verdict.unified_code == code
    assert verdict.err_code == ""
    assert verdict.status == status
    assert str(verdict.kind) == kind
    assert verdict.retryable is retryable


@pytest.mark.parametrize(("code", "retryable"), [("S00RZ999", False), ("S00QZ999", True)])
def test_unknown_unified_code_without_status_keeps_prefix_policy(code: str, retryable: bool) -> None:
    verdict = verdict_for(code, None)
    assert (verdict.unified_code, verdict.status, verdict.kind, verdict.retryable) == (code, None, None, retryable)


@pytest.mark.parametrize(
    ("code", "status", "retryable"),
    [
        ("S00RA001", 422, False),
        ("S00RP001", 403, False),
        ("S00RZ999", 502, False),
        # User-initiated stop/cancel: terminal beside the prefix rule.
        ("S00QB007", 418, False),
        ("S00QQ004", 409, False),
        ("S00QQ002", 408, True),
        ("S00QB008", 499, True),
        ("S00QA099", 403, True),
        ("S00QZ999", 409, True),
        ("S00UM1001", 502, True),
        ("S00UN504", 408, True),
        ("S00UN502", 502, True),
    ],
)
def test_retryable_prefix_policy(code: str, status: int, retryable: bool) -> None:
    """Every current or future S00 code follows the R-prefix rule through translation, bar the stop/cancel pair."""
    verdict = verdict_for(code, status)
    assert verdict.unified_code == code
    assert verdict.retryable is retryable

    translated = translate_gateway_failure(_Bare({"code": status, "error_code": code, "message": "future"}))
    assert translated is not None
    assert translated.retryable is retryable
    carrier = read(translated)
    assert carrier is not None
    assert carrier.unified_code == code
    assert carrier.retryable is retryable
    assert classify_error(translated).transient is retryable


@pytest.mark.parametrize(
    ("code", "retryable"),
    [
        ("S00QZ999", True),
        ("S00RZ999", False),
        ("QUEUE_FULL", True),
        ("INVALID_REQUEST", False),
        ("FUTURE_LEGACY_CODE", False),
        (None, False),
    ],
    ids=["unknown-q", "unknown-r", "legacy-retryable", "legacy-terminal", "unknown-legacy", "missing"],
)
def test_retryable_rejection_prefix_policy_keeps_legacy_behavior(code: str | None, retryable: bool) -> None:
    """With no raw body, the first argument alone follows the unified prefix or known-legacy policy."""
    assert retryable_rejection(code, None) is retryable


@pytest.mark.parametrize(
    ("alias", "canonical", "legacy", "status", "kind"),
    [
        ("S00QA001", "S00RA001", "INVALID_REQUEST", 422, "request_rejected"),
        ("S00QA002", "S00RA002", "", 422, "request_rejected"),
        ("S00QA003", "S00RA003", "", 422, "request_rejected"),
        ("S00QA004", "S00RA004", "INVALID_MODEL", 404, "request_rejected"),
        ("S00QP001", "S00RP001", "MODEL_PERMISSION_DENIED", 403, "auth_failed"),
        ("S00QP002", "S00RP002", "URL_PERMISSION_DENIED", 403, "auth_failed"),
        ("S00QP003", "S00RP003", "MODEL_TIME_WINDOW_VIOLATION", 403, "auth_failed"),
        ("S00QP004", "S00RP004", "BLACKLIST_REJECT", 403, "auth_failed"),
        ("S00QP005", "S00RP005", "API_ACCESS_DENIED", 403, "auth_failed"),
    ],
)
def test_qa_qp_aliases_keep_the_actual_unified_code(
    alias: str, canonical: str, legacy: str, status: int, kind: str
) -> None:
    alias_verdict = verdict_for(alias, None)
    canonical_verdict = verdict_for(canonical, None)

    assert (alias_verdict.status, str(alias_verdict.kind), alias_verdict.err_code) == (status, kind, legacy)
    assert alias_verdict.unified_code == alias
    assert alias_verdict.retryable is True
    assert canonical_verdict.retryable is False

    translated = translate_gateway_failure(_Bare({"code": status, "error_code": alias, "message": "alias"}))
    assert translated is not None
    assert translated.code == alias
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.unified_code, carrier.retryable) == (alias, True)


def test_unknown_in_band_code_is_preserved_and_logged(detail_records: list[Any]) -> None:
    translated = translate_gateway_failure(
        _Bare({"code": 403, "error_code": "S00QA099", "message": "future gateway failure"})
    )

    assert translated is not None
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.unified_code, carrier.err_code, carrier.status) == ("S00QA099", "", 403)
    assert any("网关未知状态码：code=S00QA099 status=403" in record.getMessage() for record in detail_records)


# --- T4/T5: in-band translation ----------------------------------------------


@pytest.mark.parametrize("field", ["error_code", "err_code"])
def test_frame_field_spellings(field: str) -> None:
    body = {"code": 429, field: "S00QQ001", "message": "模型排队已满，请稍后重试"}
    translated = translate_gateway_failure(_Bare(body))
    assert translated is not None
    assert translated.kind is not None
    assert translated.retryable is True
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.err_code, carrier.unified_code, carrier.status) == ("QUEUE_FULL", "S00QQ001", 429)


def test_up001_translation_reaches_failure_fields() -> None:
    """The authoritative UP code keeps both providerCode and errorCode end to end."""
    translated = translate_gateway_failure(
        _Bare({"code": 408, "error_code": "S00UP001", "message": "模型请求超时", "traceId": "trace-up001"})
    )

    assert translated is not None
    assert translated.code == "S00UP001"
    assert str(translated.kind) == "request_rejected"
    assert translated.retryable is True
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.err_code, carrier.unified_code, carrier.status, carrier.retryable) == (
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        408,
        True,
    )

    facts = failure_facts(translated)
    assert facts is not None
    assert (facts.err_code, facts.unified_code, facts.status_code, facts.retryable) == (
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        408,
        True,
    )
    assert str(facts.kind) == "request_rejected"
    assert facts.trace_id == "trace-up001"

    fields = failure_fields(facts, None, None)
    assert fields["providerCode"] == "UPSTREAM_TIMEOUT"
    assert fields["errorCode"] == "S00UP001"
    assert (fields["httpStatus"], fields["kind"], fields["retryable"], fields["requestId"]) == (
        408,
        "request_rejected",
        True,
        "trace-up001",
    )


@pytest.mark.parametrize(
    ("body", "legacy", "kind", "retryable"),
    [
        ({"code": "QUEUE_FULL", "message": "满"}, "QUEUE_FULL", "rate_limited", True),
        ({"err_code": "QUEUE_TIMEOUT", "message": "超时"}, "QUEUE_TIMEOUT", "request_rejected", False),
        (
            {"code": 403, "err_code": "MODEL_PERMISSION_DENIED", "message": "无权限"},
            "MODEL_PERMISSION_DENIED",
            "auth_failed",
            False,
        ),
    ],
)
def test_legacy_frame_shapes_unchanged(body: dict[str, Any], legacy: str, kind: str, retryable: bool) -> None:
    translated = translate_gateway_failure(_Bare(body))
    assert translated is not None
    assert translated.code == legacy
    assert str(translated.kind) == kind
    assert translated.retryable is retryable
    carrier = read(translated)
    assert carrier is not None
    assert carrier.err_code == legacy


def test_numeric_code_alone_is_not_a_gateway_failure() -> None:
    assert translate_gateway_failure(_Bare({"code": 429, "message": "slow down"})) is None


def test_llm_code_is_not_a_gateway_field() -> None:
    # Settled with the other clients on 2026-12-08: the 8-digit codes ride
    # ``error_code``; the spec's stray ``llm_code`` heading is not a field.
    assert translate_gateway_failure(_Bare({"code": 502, "llm_code": "S00UM1001"})) is None


# --- T6: out-of-band observation ---------------------------------------------


@pytest.mark.parametrize("header", ["x-csas-status-code", "x-csas-staus-code"])
def test_outband_reads_status_header(header: str) -> None:
    body = json.dumps({"success": False, "code": 429, "message": "模型排队已满，请稍后重试"}).encode()
    observer = OutbandGatewayObserver()
    asyncio.run(observer.before_response_body(_Context(), 500, httpx.Headers({header: "S00QQ001"}), body))
    assert header_code(httpx.Headers({header: "S00QQ001"})) == "S00QQ001"
    assert header_code(httpx.Headers({})) is None


def test_outband_reads_contract_a_code(detail_records: list[Any]) -> None:
    body = json.dumps({"error": {"code": "S00QQ001", "message": "满", "traceId": "t-1"}}).encode()
    observer = OutbandGatewayObserver()
    # Observation only: no exception, no change — the call must simply not raise.
    asyncio.run(observer.before_response_body(_Context(), 429, httpx.Headers({}), body))

    assert any(
        "网关带外错误" in record.getMessage()
        and "code=S00QQ001" in record.getMessage()
        and "errCode=QUEUE_FULL" in record.getMessage()
        for record in detail_records
    )


def test_outband_logs_unknown_contract_a_code(detail_records: list[Any]) -> None:
    body = json.dumps({"error": {"code": "S00QQ099", "message": "future", "traceId": "t-2"}}).encode()
    observer = OutbandGatewayObserver()

    asyncio.run(observer.before_response_body(_Context(), 429, httpx.Headers({}), body))

    assert any(
        "网关带外错误" in record.getMessage() and "code=S00QQ099" in record.getMessage() for record in detail_records
    )


# --- T7/T8: the carrier on an out-of-band failure -----------------------------


def test_gateway_failure_retryable_defaults_to_none() -> None:
    failure = GatewayFailure(status=502, err_code="UPSTREAM_ERROR")
    assert failure.retryable is None


def test_outband_attach_from_exception() -> None:
    exc = _Bare(
        {"success": False, "code": 429, "error": {"code": "QUEUE_FULL", "traceId": "t-9"}},
        status=429,
        headers={"x-csas-status-code": "S00QQ001"},
    )
    attach_outband_failure(exc)
    carrier = read(exc)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id) == (
        429,
        "QUEUE_FULL",
        "S00QQ001",
        "t-9",
    )
    assert carrier.retryable is True


def test_exchange_recorder_failed_attaches_outband_carrier_end_to_end() -> None:
    from chrys.service.llm.observer import ExchangeRecorder

    exc = _api_status_error("S00UP001", 408, "trace-recorder-up001")
    assert read(exc) is None

    # owned=False returns after attaching, so the trace needs no methods.
    recorder = ExchangeRecorder(trace=SimpleNamespace(), owned=False)
    recorder.failed(exc)

    carrier = read(exc)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id, carrier.retryable) == (
        408,
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        "trace-recorder-up001",
        True,
    )

    classified = classify_error(exc)
    assert str(classified.kind) == "request_rejected"
    assert (classified.retryable, classified.transient) == (True, True)

    facts = failure_facts(exc)
    assert facts is not None
    assert (facts.err_code, facts.unified_code, facts.status_code, facts.retryable) == (
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        408,
        True,
    )
    assert str(facts.kind) == "request_rejected"
    assert facts.trace_id == "trace-recorder-up001"

    fields = failure_fields(facts, None, None)
    assert (fields["providerCode"], fields["errorCode"]) == ("UPSTREAM_TIMEOUT", "S00UP001")
    assert (fields["httpStatus"], fields["kind"], fields["retryable"], fields["requestId"]) == (
        408,
        "request_rejected",
        True,
        "trace-recorder-up001",
    )


def test_exchange_recorder_failed_attaches_through_chat_client_wrapper() -> None:
    """The LLM client wraps SDK status failures; the carrier must still reach facts and TUI copy."""
    from chrys.kernel.exceptions import ChatClientException
    from chrys.service.llm.observer import ExchangeRecorder

    inner = _api_status_error("S00RZ999", 502, "trace-wrapped")
    exc = ChatClientException("Chat Completions request failed", inner_exception=inner)
    exc.__cause__ = inner

    recorder = ExchangeRecorder(trace=SimpleNamespace(), owned=False)
    recorder.failed(exc)

    carrier = read(exc)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id, carrier.retryable) == (
        502,
        "",
        "S00RZ999",
        "trace-wrapped",
        False,
    )
    # classify_error reads the retry verdict off the inner SDK node (signal.source).
    assert read(inner) == carrier

    classified = classify_error(exc)
    assert str(classified.kind) == "server_error"
    assert (classified.retryable, classified.transient) == (False, False)

    facts = failure_facts(exc)
    assert facts is not None
    assert (facts.err_code, facts.unified_code, facts.status_code, facts.retryable) == (None, "S00RZ999", 502, False)
    fields = failure_fields(facts, None, None)
    assert (fields["errorCode"], fields["httpStatus"], fields["requestId"]) == ("S00RZ999", 502, "trace-wrapped")
    assert append_unified_code("身份验证未通过，请重新登录。", facts) == "身份验证未通过，请重新登录。(S00RZ999)"


def test_translate_gateway_failure_through_chat_client_wrapper() -> None:
    """A wrapped in-band gateway failure still translates with its carrier and facts."""
    from chrys.kernel.exceptions import ChatClientException

    inner = _Bare({"code": 408, "error_code": "S00UP001", "message": "模型请求超时", "traceId": "trace-wrapped-inband"})
    exc = ChatClientException("Chat Completions request failed", inner_exception=inner)
    exc.__cause__ = inner

    translated = translate_gateway_failure(exc)

    assert translated is not None
    assert (translated.code, translated.retryable, str(translated.kind)) == (
        "S00UP001",
        True,
        "request_rejected",
    )
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id, carrier.retryable) == (
        408,
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        "trace-wrapped-inband",
        True,
    )
    facts = failure_facts(translated)
    assert facts is not None
    assert (facts.err_code, facts.unified_code, facts.status_code, facts.trace_id, facts.retryable) == (
        "UPSTREAM_TIMEOUT",
        "S00UP001",
        408,
        "trace-wrapped-inband",
        True,
    )


def test_wrapped_non_gateway_body_is_not_translated() -> None:
    """Reading through the wrapper chain must not turn a non-gateway failure into a gateway one."""
    from chrys.kernel.exceptions import ChatClientException

    inner = _Bare({"code": 400, "message": "bad request", "traceId": "trace-plain"})
    exc = ChatClientException("Chat Completions request failed", inner_exception=inner)
    exc.__cause__ = inner

    assert translate_gateway_failure(exc) is None


def test_wrapped_inner_legacy_err_code_is_still_a_gateway_failure() -> None:
    """Chain scanning leaves the ``err_code`` rule as it is: an unknown legacy code still reads as one."""
    body = {"err_code": "WHATEVER_UNKNOWN", "code": 502, "message": "上游服务调用失败", "traceId": "trace-unknown"}
    plain = translate_gateway_failure(_Bare(body))
    inner = _Bare(body)
    outer = _Bare({"code": 400, "message": "outer said no", "traceId": "outer-trace"})
    outer.__cause__ = inner
    wrapped = translate_gateway_failure(outer)

    assert plain is not None
    assert wrapped is not None
    assert (wrapped.code, wrapped.retryable, str(wrapped.kind)) == (plain.code, plain.retryable, str(plain.kind))
    plain_carrier = read(plain)
    wrapped_carrier = read(wrapped)
    assert plain_carrier is not None
    assert wrapped_carrier is not None
    assert (
        wrapped_carrier.status,
        wrapped_carrier.err_code,
        wrapped_carrier.unified_code,
        wrapped_carrier.trace_id,
        wrapped_carrier.retryable,
    ) == (
        plain_carrier.status,
        plain_carrier.err_code,
        plain_carrier.unified_code,
        plain_carrier.trace_id,
        plain_carrier.retryable,
    )


def test_a_node_with_its_own_http_status_is_not_descended() -> None:
    """The classifier's walk stops below a node that answered HTTP, so its gateway body stays unread."""
    inner = _Bare({"code": 408, "error_code": "S00UP001", "message": "模型请求超时"})
    outer = _Bare({"code": 400}, status=500)
    outer.__cause__ = inner

    assert translate_gateway_failure(outer) is None


def test_outband_attach_maps_legacy_code_to_unified(detail_records: list[Any]) -> None:
    """A legacy-only contract-A body still reaches ACP and the log with its known 8-digit counterpart."""
    exc = _Bare(
        {"success": False, "code": 429, "error": {"code": "QUEUE_FULL", "traceId": "t-9"}},
        status=429,
    )
    attach_outband_failure(exc)
    carrier = read(exc)
    assert carrier is not None
    assert (carrier.err_code, carrier.unified_code) == ("QUEUE_FULL", "S00QQ001")
    assert carrier.retryable is True
    assert any(
        "code=S00QQ001" in record.getMessage() and "errCode=QUEUE_FULL" in record.getMessage()
        for record in detail_records
    )


def test_outband_attach_preserves_and_logs_unknown_code(detail_records: list[Any]) -> None:
    exc = _Bare(
        {"error": {"code": "S00QQ099", "message": "future", "traceId": "t-10"}},
        status=429,
    )

    attach_outband_failure(exc)

    carrier = read(exc)
    assert carrier is not None
    assert (carrier.unified_code, carrier.err_code, carrier.status, carrier.trace_id) == (
        "S00QQ099",
        "",
        429,
        "t-10",
    )
    assert carrier.retryable is True
    assert any("网关未知状态码：code=S00QQ099 status=429" in record.getMessage() for record in detail_records)


def test_attach_does_not_overwrite() -> None:
    exc = _Bare({"error": {"code": "S00QQ001"}}, status=429, headers={"x-csas-status-code": "S00QB012"})
    attach_outband_failure(exc)
    first = read(exc)
    attach_outband_failure(exc)
    assert read(exc) == first


def test_attach_ignores_non_gateway_failures() -> None:
    exc = _Bare({"error": {"code": "invalid_request_error"}}, status=400)
    attach_outband_failure(exc)
    assert read(exc) is None


@pytest.mark.parametrize(
    ("code", "status", "legacy", "kind", "retryable"),
    [
        ("S00RA001", 422, "INVALID_REQUEST", "request_rejected", False),
        ("S00RP001", 403, "MODEL_PERMISSION_DENIED", "auth_failed", False),
        ("S00RZ999", 502, "", "server_error", False),
        ("S00QQ002", 408, "QUEUE_TIMEOUT", "request_rejected", True),
        ("S00QZ999", 409, "", "request_rejected", True),
    ],
)
def test_outband_retryable_override_reaches_classifier(
    code: str, status: int, legacy: str, kind: str, retryable: bool
) -> None:
    """A real SDK status error carries the prefix verdict through every consumer."""
    exc = _api_status_error(code, status, "trace-retry")
    attach_outband_failure(exc)

    carrier = read(exc)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id, carrier.retryable) == (
        status,
        legacy,
        code,
        "trace-retry",
        retryable,
    )

    classified = classify_error(exc)
    assert str(classified.kind) == kind
    assert classified.retryable is retryable
    assert classified.transient is retryable

    facts = failure_facts(exc)
    assert facts is not None
    assert (str(facts.kind), facts.retryable, facts.status_code) == (kind, retryable, status)
    assert (facts.err_code, facts.unified_code, facts.trace_id) == (legacy or None, code, "trace-retry")

    fields = failure_fields(facts, None, None)
    assert (fields["kind"], fields["retryable"], fields["statusCode"]) == (kind, retryable, status)
    assert (fields["httpStatus"], fields["errorCode"], fields["requestId"]) == (status, code, "trace-retry")
    if legacy:
        assert fields["providerCode"] == legacy
    else:
        assert "providerCode" not in fields


class _ExplodingRetryableCarrier:
    """A carrier whose retry verdict cannot be read."""

    def __init__(self, status: int) -> None:
        self.status = status
        self.err_code = "QUEUE_TIMEOUT"
        self.trace_id = "trace-invalid-retry"
        self.unified_code = "S00QQ002"

    @property
    def retryable(self) -> bool:
        raise RuntimeError("retryable read failed")


_RETRYABLE_READ_ERROR = object()


@pytest.mark.parametrize(
    ("status", "expected_transient"),
    [(500, True), (400, False)],
    ids=["transient", "terminal"],
)
@pytest.mark.parametrize(
    "override",
    [
        pytest.param(1, id="int"),
        pytest.param("true", id="string"),
        pytest.param(None, id="none"),
        pytest.param(_RETRYABLE_READ_ERROR, id="read-error"),
    ],
)
def test_classifier_ignores_invalid_retryable_override(status: int, expected_transient: bool, override: Any) -> None:
    """Only a real bool carrier verdict may replace the classifier's own transient decision."""
    exc = _api_status_error("S00QQ002", status, "trace-invalid-retry")
    baseline = classify_error(exc)
    assert (baseline.transient, baseline.retryable) == (expected_transient, expected_transient)

    carrier: Any
    if override is _RETRYABLE_READ_ERROR:
        carrier = _ExplodingRetryableCarrier(status)
    else:
        carrier = GatewayFailure(
            status=status,
            err_code="QUEUE_TIMEOUT",
            trace_id="trace-invalid-retry",
            unified_code="S00QQ002",
            retryable=override,
        )
    setattr(exc, CARRIER_ATTRIBUTE, carrier)

    classified = classify_error(exc)

    assert classified.kind == baseline.kind
    assert (classified.transient, classified.retryable) == (expected_transient, expected_transient)

    facts = failure_facts(exc)

    assert facts is not None
    assert (str(facts.kind), facts.retryable, facts.status_code) == (str(baseline.kind), expected_transient, status)
    assert (facts.err_code, facts.unified_code, facts.trace_id) == (
        "QUEUE_TIMEOUT",
        "S00QQ002",
        "trace-invalid-retry",
    )


def test_retryable_override_keeps_owner_terminal_veto() -> None:
    from chrys.service.context.compaction.last_words import LastWordsGenerationError

    exc = _api_status_error("S00QQ002", 408, "trace-owner")
    attach_outband_failure(exc)
    carrier = read(exc)
    assert carrier is not None
    assert carrier.retryable is True
    owner = LastWordsGenerationError("last words exhausted")
    owner.__cause__ = exc

    classified = classify_error(owner)

    assert classified.transient is True
    assert classified.retryable is False


# --- T14/T15: the ACP fields -------------------------------------------------


def test_error_code_added_beside_provider_code() -> None:
    facts = FailureFacts(
        kind=verdict_for("S00QQ001", None).kind,  # type: ignore[arg-type]
        retryable=True,
        status_code=429,
        err_code="QUEUE_FULL",
        trace_id="t-1",
        unified_code="S00QQ001",
    )
    fields = failure_fields(facts, None, None)
    assert fields["providerCode"] == "QUEUE_FULL"
    assert fields["errorCode"] == "S00QQ001"
    assert fields["httpStatus"] == 429
    assert fields["requestId"] == "t-1"


def test_qq008_keeps_legacy_provider_code() -> None:
    verdict = verdict_for("S00QQ008", None)
    facts = FailureFacts(
        kind=verdict.kind,  # type: ignore[arg-type]
        retryable=verdict.retryable,
        status_code=verdict.status,
        err_code=verdict.err_code,
        unified_code=verdict.unified_code,
    )

    fields = failure_fields(facts, None, None)

    assert fields["providerCode"] == "INVALID_REQUEST"
    assert fields["errorCode"] == "S00QQ008"
    assert fields["httpStatus"] == 400


def test_unknown_unified_code_is_not_a_legacy_provider_code() -> None:
    verdict = verdict_for("S00QQ099", 429)
    facts = FailureFacts(
        kind=verdict.kind,  # type: ignore[arg-type]
        retryable=verdict.retryable,
        status_code=verdict.status,
        err_code=verdict.err_code,
        unified_code=verdict.unified_code,
    )

    fields = failure_fields(facts, None, None)

    assert fields["errorCode"] == "S00QQ099"
    assert "providerCode" not in fields


def test_error_code_absent_without_carrier() -> None:
    facts = FailureFacts(kind=verdict_for("QUEUE_TIMEOUT", None).kind, retryable=False, status_code=408)  # type: ignore[arg-type]
    fields = failure_fields(facts, None, None)
    assert "errorCode" not in fields
    assert "providerCode" not in fields


def test_unified_only_scene_still_reports_code() -> None:
    # S00QB012 (QPS throttling) has no legacy errCode: providerCode stays absent,
    # errorCode must still reach the wire.
    facts = FailureFacts(
        kind=verdict_for("S00QB012", None).kind,  # type: ignore[arg-type]
        retryable=True,
        status_code=429,
        unified_code="S00QB012",
    )
    fields = failure_fields(facts, None, None)
    assert fields["errorCode"] == "S00QB012"
    assert "providerCode" not in fields


def test_is_gateway_code_covers_both_vocabularies() -> None:
    assert is_gateway_code("QUEUE_FULL")
    assert is_gateway_code("S00QQ001")
    assert is_gateway_code("S00QQ099")
    assert is_gateway_code("S00UM1001")
    assert not is_gateway_code("rate_limit_exceeded")


@pytest.mark.parametrize("code", ["S00", "S00abc", "S00QQ0010", "S00QQ01", "S00Q1", "s00QQ001", "S00UM"])
def test_malformed_code_never_reads_as_a_gateway_failure(code: str) -> None:
    """Only the gateway's 8-digit shape qualifies; a bare ``S00`` prefix is not enough."""
    assert not is_gateway_code(code)

    frame = _Bare({"error_code": code, "code": 409, "message": "malformed"})
    assert translate_gateway_failure(frame) is None

    outband = _Bare({"error": {"code": code}}, status=409, headers={"x-csas-status-code": code})
    attach_outband_failure(outband)
    assert read(outband) is None


def test_non_gateway_body_code_does_not_steer_the_verdict() -> None:
    """Another provider's error.code spelling a legacy gateway name is not a gateway failure."""
    exc = _Bare({"error": {"code": "NETWORK_ERROR", "message": "upstream went away"}}, status=502)
    attach_outband_failure(exc)
    assert read(exc) is None
    assert classify_error(exc).retryable is True


# --- stream-side out-of-band failure (a real HTTP 401 while opening the SSE stream) --


def _stream_401(code: str, *, message: str) -> BaseException:
    """The exact shape the gateway sent: contract B body + status-code response header, wrapped by the LLM client."""
    from openai import APIStatusError

    from chrys.foundation.errors.route import ROUTE_EXTENSION_KEY, RouteFacts, origin_of
    from chrys.kernel.exceptions import ChatClientException

    body = {"success": False, "message": message, "code": 401, "detail": "token is empty", "result": None, "e": None}
    request = httpx.Request("POST", "http://81.89.182.150/aicoding/api/v3/chat/completions")
    target = origin_of(str(request.url))
    assert target is not None
    request.extensions[ROUTE_EXTENSION_KEY] = RouteFacts(target, None, first_hop_reached=True)
    response = httpx.Response(401, headers={"x-csas-status-code": code}, request=request, json=body)
    sdk_error = APIStatusError(message, response=response, body=body)
    return ChatClientException(f"Chat Completions request failed: {message}", inner_exception=sdk_error)


def _stream_failure(code: str, *, status: int, message: str) -> BaseException:
    """A real SDK status error wrapped the way ``raise … from ex`` wraps it.

    Unlike ``_stream_401`` this sets ``__cause__`` explicitly, so the default
    (pre-carrier) retry verdict is driven by the HTTP status — matching the
    shape used for the design §13.9 side-effect table.
    """
    from openai import APIStatusError

    from chrys.foundation.errors.route import ROUTE_EXTENSION_KEY, RouteFacts, origin_of
    from chrys.kernel.exceptions import ChatClientException

    body = {"success": False, "message": message, "code": status, "detail": "token is empty", "result": None, "e": None}
    request = httpx.Request("POST", "http://81.89.182.150/aicoding/api/v3/chat/completions")
    target = origin_of(str(request.url))
    assert target is not None
    request.extensions[ROUTE_EXTENSION_KEY] = RouteFacts(target, None, first_hop_reached=True)
    response = httpx.Response(status, headers={"x-csas-status-code": code}, request=request, json=body)
    sdk_error = APIStatusError(message, response=response, body=body)
    wrapped = ChatClientException(f"Chat Completions request failed: {message}", inner_exception=sdk_error)
    wrapped.__cause__ = sdk_error
    return wrapped


class _RecordingSink:
    """The one method the exchange markers need: queue the draft, keep it readable."""

    def __init__(self) -> None:
        self.drafts: list[Any] = []

    def emit_soon(self, draft: Any) -> None:
        self.drafts.append(draft)


def _recording_trajectory() -> tuple[TrajectoryContext, _RecordingSink]:
    """A real ``TrajectoryContext`` narrowed to one exchange, over a recording sink."""
    sink = _RecordingSink()
    context = TrajectoryContext(
        sink=sink,  # type: ignore[arg-type]
        session_id="session-stream-test",
        actor=main_actor("session-stream-test"),
        turn_id="turn-1",
        cycle_operation_id="cycle-1",
        exchange_operation_id="exchange-1",
    )
    return context, sink


class _StreamFailureClient(WireClient):
    """A minimal wire client whose stream dies with *error* on its first pull.

    Drives the real ``WireClient._inner_get_response`` — the one exit every
    protocol's stream crosses — over a real ``ResponseStream``. The failure
    shape is the client's own wrapping of the SDK error; ``observer=None``
    (the default) is the state a wire client is in when the session records
    no trajectory, which is exactly the case the stream hook exists for.
    """

    model = "test-model"

    def __init__(self, error: BaseException, *, observer: WireCallObserver | None = None) -> None:
        super().__init__(observer=observer)
        self._error = error

    def _send(self, **kwargs: Any) -> Any:
        raise AssertionError("only the stream path is under test here")

    def _open_stream(self, **kwargs: Any) -> Any:
        error = self._error

        async def updates() -> Any:
            raise error
            yield  # pragma: no cover - makes this an async generator

        return ResponseStream(updates())


class _StreamSuccessClient(WireClient):
    """A minimal wire client whose stream completes with one update and a final response."""

    model = "test-model"

    def _send(self, **kwargs: Any) -> Any:
        raise AssertionError("only the stream path is under test here")

    def _open_stream(self, **kwargs: Any) -> Any:
        async def updates() -> Any:
            yield ChatResponseUpdate(contents=[Content.from_text("done")])

        return ResponseStream(updates(), finalizer=ChatResponse.from_updates)


async def _consume_failing_stream(stream: Any) -> BaseException | None:
    try:
        async for _ in stream:
            pass
    except BaseException as exc:
        return exc
    return None


def test_stream_open_http_401_carries_the_gateway_code_without_a_trace() -> None:
    """A stream that fails while opening (HTTP 401, no SSE frame) carries its 8-digit code — no trace needed.

    Driven through the real ``_inner_get_response`` with no observer at all,
    which is the state the fix targets: the exchange recorder only reports
    owned streams, so before this change a main-agent stream failure lost the
    code entirely (design §13.2). The hook installed at the wire exit attaches
    it here, and the TUI copy ends with the code.
    """
    wrapped = _stream_401("S00RA003", message="身份验证未通过，请重新登录。")
    client = _StreamFailureClient(wrapped)

    stream = client._inner_get_response(messages=[], stream=True, options={})
    caught = asyncio.run(_consume_failing_stream(stream))

    assert caught is wrapped
    carrier = read(caught)
    assert carrier is not None
    assert (carrier.status, carrier.unified_code, carrier.err_code) == (401, "S00RA003", "")
    facts = failure_facts(caught)
    assert facts is not None and facts.unified_code == "S00RA003"
    assert append_unified_code("身份验证未通过，请重新登录。", facts).endswith("(S00RA003)")


def test_stream_failure_with_a_loop_owned_trace_attaches_without_closing_it() -> None:
    """A loop-handed (non-owned) trace keeps its own ending while the carrier still lands.

    The loop passes its trace down through ``client_kwargs``; the recorder must
    never close it (first-close-wins belongs to the loop's unwinding), and the
    gateway hook must not touch it either. Only the start marker is recorded —
    the exception still carries the code.
    """
    wrapped = _stream_401("S00RA003", message="身份验证未通过，请重新登录。")
    context, sink = _recording_trajectory()
    client = _StreamFailureClient(wrapped, observer=WireCallObserver())

    stream = client._inner_get_response(
        messages=[Message("user", ["hi"])],
        stream=True,
        options={},
        **{TRAJECTORY_EXCHANGE_KWARG: ExchangeTrace(context)},
    )
    caught = asyncio.run(_consume_failing_stream(stream))

    assert caught is wrapped
    assert read(wrapped) is not None
    assert [draft.event_type for draft in sink.drafts] == [EventType.MODEL_EXCHANGE_STARTED]


def test_stream_failure_owned_side_call_still_closes_its_exchange() -> None:
    """An owned (side-call) stream failure closes its own exchange with ERROR, and the carrier lands.

    Pins that the recorder's own path — restored verbatim by the revert —
    still attaches and closes on owned streams. The wire-exit gateway hook is
    redundant here by design: the recorder hook registers first and attaches
    the carrier, and the idempotent gateway hook finds it already attached.
    """
    from chrys.foundation.trajectory.context import side_call_scope, trajectory_scope

    wrapped = _stream_401("S00RA003", message="身份验证未通过，请重新登录。")
    context, sink = _recording_trajectory()
    client = _StreamFailureClient(wrapped, observer=WireCallObserver())

    with trajectory_scope(context), internal_side_call_scope(), side_call_scope(ActorRole.COMPLETER):
        stream = client._inner_get_response(messages=[Message("user", ["hi"])], stream=True, options={})
        caught = asyncio.run(_consume_failing_stream(stream))

    assert caught is wrapped
    assert read(wrapped) is not None
    assert [draft.event_type for draft in sink.drafts] == [
        EventType.MODEL_EXCHANGE_STARTED,
        EventType.MODEL_EXCHANGE_FINISHED,
    ]
    assert sink.drafts[-1].payload["outcome"] == ExchangeOutcome.ERROR


def test_stream_failure_keeps_an_in_band_carrier() -> None:
    """A stream error that already carries an in-band carrier keeps it: the first verdict wins."""
    from chrys.service.aixcoding.gateway_status.carrier import attach

    wrapped = _stream_401("S00RA003", message="身份验证未通过，请重新登录。")
    in_band = GatewayFailure(status=401, err_code="", trace_id=None, unified_code="S00RA003", retryable=False)
    attach(wrapped, in_band)
    client = _StreamFailureClient(wrapped)

    stream = client._inner_get_response(messages=[], stream=True, options={})
    caught = asyncio.run(_consume_failing_stream(stream))

    assert caught is wrapped
    assert read(wrapped) is in_band


def test_a_succeeding_stream_flows_through_the_hook_unchanged() -> None:
    """A successful stream keeps its final response: the hook runs at cleanup, reads no error, does nothing.

    The no-attach property is structural — a success leaves ``_stream_error``
    empty (design §13.3 / §六假设 10) — so this anchor pins the observable half:
    a hook-carrying success still finalizes into the very same response on the
    real wire path.
    """
    client = _StreamSuccessClient()

    stream = client._inner_get_response(messages=[], stream=True, options={})
    final = asyncio.run(stream.get_final_response())

    assert [content.text for message in final.messages for content in message.contents] == ["done"]


def test_the_stream_hook_ignores_non_stream_objects() -> None:
    """``install_stream_failure_hook`` accepts only ``ResponseStream``s: anything else is a no-op."""
    from chrys.service.aixcoding.gateway_status import install_stream_failure_hook

    install_stream_failure_hook(object())
    install_stream_failure_hook(None)
    install_stream_failure_hook("not a stream")


def test_a_failing_non_stream_response_stays_unhooked() -> None:
    """A bare client's failing non-stream response stays carrier-free: the hook targets streams only.

    Non-streaming failures report through the recorder's ``failed()``; a client
    with no trace has no recorder there, and covering that remains design
    §13.8's recorded non-goal. The pin is that the wire-exit hook never treats
    an awaitable result as a stream.
    """

    class _FailingResponseClient(WireClient):
        model = "test-model"

        def __init__(self, error: BaseException) -> None:
            super().__init__()
            self._error = error

        def _send(self, **kwargs: Any) -> Any:
            error = self._error

            async def response() -> Any:
                raise error

            return response()

        def _open_stream(self, **kwargs: Any) -> Any:
            raise AssertionError("only the non-stream path is under test here")

    wrapped = _stream_401("S00RA003", message="身份验证未通过，请重新登录。")
    client = _FailingResponseClient(wrapped)
    pending = client._inner_get_response(messages=[], stream=False, options={})

    async def await_response() -> Any:
        return await pending

    caught: BaseException | None = None
    try:
        asyncio.run(await_response())
    except BaseException as exc:
        caught = exc

    assert caught is wrapped
    assert read(wrapped) is None


@pytest.mark.parametrize(
    ("code", "status", "gateway_retryable"),
    [
        ("S00RP001", 503, False),  # R domain: carrier overrides a retryable HTTP status
        ("S00UM1001", 400, True),  # non-R: carrier overrides a terminal HTTP status
    ],
    ids=["r-domain-overrides-retryable-status", "non-r-overrides-terminal-status"],
)
def test_stream_failure_retryable_follows_carrier(code: str, status: int, gateway_retryable: bool) -> None:
    """The accepted side effect: a stream failure's retry verdict follows the attached carrier.

    The exception is wrapped with ``__cause__`` (the client's ``raise … from ex``
    shape), so without the carrier ``classify_error`` would decide from the HTTP
    status alone — the opposite verdict in both cases below. Once the wire-exit
    hook attaches the carrier, the gateway's prefix verdict wins, matching
    design §13.9.
    """
    wrapped = _stream_failure(code, status=status, message="网关拒绝")
    baseline = classify_error(wrapped)
    assert baseline.retryable is (not gateway_retryable)  # carrier-free verdict is the opposite

    client = _StreamFailureClient(wrapped)
    stream = client._inner_get_response(messages=[], stream=True, options={})
    caught = asyncio.run(_consume_failing_stream(stream))

    assert caught is wrapped
    assert wrapped.__cause__ is not None
    carrier = read(wrapped)
    assert carrier is not None
    assert (carrier.unified_code, carrier.retryable) == (code, gateway_retryable)

    classified = classify_error(wrapped)
    assert classified.retryable is gateway_retryable
    assert classified.transient is gateway_retryable

    facts = failure_facts(wrapped)
    assert facts is not None
    assert (facts.unified_code, facts.retryable) == (code, gateway_retryable)
    fields = failure_fields(facts, None, None)
    assert fields["errorCode"] == code
    assert fields["retryable"] is gateway_retryable
