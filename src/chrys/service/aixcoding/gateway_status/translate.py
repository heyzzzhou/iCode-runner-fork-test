# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Recognise the gateway's unified failures and translate them for the classifier.

The OpenAI SDK raises any in-band SSE event whose data carries an ``error`` key
as a bare ``APIError`` whose ``body`` is that error object — the shape of the
gateway's ``stream_error`` end frame and of its queue rejections alike. The
guard asks this module first: a recognised body becomes a
:class:`~chrys.foundation.errors.ProviderResponseError` with the mapping's
kind and retry decision and the gateway's own Chinese message, carrying a
:class:`GatewayFailure` for ``failure_facts`` and the ACP wire.

Anything that does not read as a gateway failure returns ``None`` and the
caller keeps its existing path; this function never raises (R9 degradation).
"""

from __future__ import annotations

import logging
from typing import Any

from chrys.foundation.errors import ProviderResponseError, iter_explicit_graph

from .carrier import GatewayFailure, attach
from .codes import (
    KNOWN_ERR_CODES,
    is_gateway_code,
    is_unified_code_shape,
    is_unknown_unified_code,
    verdict_for,
)

_detail_logger = logging.getLogger("aixcoding.detail.gateway_status")
"""File-only technical channel (ADR-0017): reaches a file on every surface, at
DETAIL level. Technical events stay out of the main volume."""

# Same bound as the queue guard's frame preview: enough to identify a failure
# in the detail log, never a whole body.
_MAX_LOGGED_MESSAGE = 500
_MIN_STATUS = 100
_MAX_STATUS = 599


def translate_gateway_failure(exc: BaseException) -> ProviderResponseError | None:
    """The translated gateway failure for *exc*, or ``None`` when it is not one.

    A body qualifies when it names a gateway code in any of the supported
    spellings: the 8-digit ``error_code`` (the v2 ``stream_error`` frame), the
    legacy ``err_code`` (v1 frames), or a ``code`` string from the gateway
    vocabulary (the queue rejections' shape, which the spec keeps for old
    clients). The table header's ``llm_code`` is a typo by owner ruling and is
    deliberately not read. A numeric-only ``code`` alone is never enough: other
    providers send those in-band, and this translation must stay gateway-scoped.

    The LLM client wraps SDK failures in a ``ChatClientException``, so the body
    is read from :func:`gateway_node` — the first explicit node that names a
    gateway code — never from ``__context__``.
    """
    try:
        body = _gateway_body(exc)
        if body is None:
            return None
        err_code = _code_of(body)
        if err_code is None:
            return None
        status = _status_of(body)
        verdict = verdict_for(err_code, status)
        message = _message_of(body, err_code)
        failure = GatewayFailure(
            status=verdict.status,
            err_code=verdict.err_code,
            trace_id=_trace_of(body),
            unified_code=verdict.unified_code,
            retryable=verdict.retryable,
        )
        # The selected code stays on the exception; queue consumers read the
        # legacy name from the carrier so old comparisons keep working.
        error = ProviderResponseError(err_code, message, retryable=verdict.retryable, kind=verdict.kind)
        attach(error, failure)
        _detail_logger.warning(
            "网关统一状态码失败：status=%s code=%s errCode=%s traceId=%s message=%s",
            verdict.status,
            verdict.unified_code,
            failure.err_code or "-",
            failure.trace_id,
            message[:_MAX_LOGGED_MESSAGE],
        )
        if is_unknown_unified_code(err_code):
            # An 8-digit code the codebook does not know yet: the verdict above
            # degraded to the numeric status, but the gap must be visible.
            _detail_logger.warning("网关未知状态码：code=%s status=%s", err_code, status)
        return error
    except Exception:
        _detail_logger.debug("网关错误识别失败，保持既有分类路径", exc_info=True)
        return None


def unified_code_of_body(body: object) -> str | None:
    """The 8-digit code a gateway error body names, without classifying the failure.

    Log lines that must keep the old errCode read this beside it. Legacy names
    and numeric statuses answer None; an unknown ``S00…`` code of the right
    shape still answers itself so the gap stays visible in the log.
    """
    if not isinstance(body, dict):
        return None
    for key in ("error_code", "err_code", "code"):
        value = body.get(key)
        if isinstance(value, str) and is_unified_code_shape(value):
            return value
    return None


def gateway_node(exc: BaseException) -> BaseException | None:
    """The first explicit node in *exc*'s graph whose body names a gateway code.

    The LLM client wraps SDK failures in a ``ChatClientException`` (the SDK
    failure stays on the explicit cause / inner-exception chain), so a gateway
    body can sit below the top. Every reader of gateway fields picks this same
    node — a translation, its carrier and the queue notification then never
    describe two different bodies — and none of them reads ``__context__``.

    A node whose attributes raise is skipped, and a graph that cannot be walked
    answers ``None`` so the caller keeps its existing path (R9 degradation).
    """
    try:
        for node in iter_explicit_graph(exc):
            body = _body_attr(node)
            if isinstance(body, dict) and _code_of(body) is not None:
                return node
    except Exception:
        return None
    return None


def _body_attr(node: BaseException) -> object:
    try:
        return getattr(node, "body", None)
    except Exception:
        return None


def _gateway_body(exc: BaseException) -> dict[str, Any] | None:
    """The body of the node :func:`gateway_node` picks, when there is one."""
    node = gateway_node(exc)
    if node is None:
        return None
    body = _body_attr(node)
    return body if isinstance(body, dict) else None


def _code_of(body: dict[str, Any]) -> str | None:
    """The gateway code of this body, in the field its generation uses.

    ``error_code`` is the settled field for the 8-digit codes (including the
    transparent ``S00UM…`` / ``S00UN…`` ones — agreed with the other clients,
    2026-12-08); ``err_code`` is what v1 frames call it; ``code`` is the legacy
    slot the spec keeps for old clients' queue rejections.
    """
    value = body.get("error_code")
    if _is_code(value):
        return value
    # ``err_code`` is the v1 gateway field: accept any non-empty string, as that
    # shape always did — a code the codebook does not know yet still degrades to
    # its numeric status instead of slipping through unrecognised. An ``S00…``
    # value that fails the shape check is not a gateway code at all.
    value = body.get("err_code")
    if isinstance(value, str) and value and not (value.startswith("S00") and not is_unified_code_shape(value)):
        return value
    value = body.get("code")
    return value if _is_gateway_name(value) else None


def _is_code(value: object) -> bool:
    """Whether *value* is a non-empty string naming a gateway code (known or not)."""
    return isinstance(value, str) and bool(value) and (is_unified_code_shape(value) or is_gateway_code(value))


def _is_gateway_name(value: object) -> bool:
    """Whether *value* is a legacy errCode the gateway vocabulary knows."""
    return isinstance(value, str) and value in KNOWN_ERR_CODES


def _status_of(body: dict[str, Any]) -> int | None:
    """The body's numeric unified status, when it is a plain HTTP-range integer."""
    value = body.get("code")
    if type(value) is int and _MIN_STATUS <= value <= _MAX_STATUS:
        return value
    return None


def _message_of(body: dict[str, Any], err_code: str) -> str:
    """The gateway's client-facing message; the code alone when it sent none."""
    value = body.get("message")
    return value if isinstance(value, str) and value else f"网关请求失败（{err_code}）"


def _trace_of(body: dict[str, Any]) -> str | None:
    """The body's traceId, when it names one (queue rejections do; stream frames may not)."""
    value = body.get("traceId")
    return value if isinstance(value, str) and value else None
