# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Attach the gateway carrier to an out-of-band failure.

In-band failures travel as SSE error frames and are translated by
:mod:`~chrys.service.aixcoding.gateway_status.translate`. Out-of-band ones are
plain HTTP 4xx/5xx responses: the OpenAI SDK raises an ``APIStatusError`` whose
``response.headers`` carry the 8-digit code and whose body carries the numeric
status and the gateway's message — on a pending response, or on a stream that
dies while it is being opened, before the first frame could carry anything.
Nothing of that reaches the ACP wire today, so this module copies it onto the
exception as a :class:`GatewayFailure` — the same carrier ``failure_facts``
already reads for in-band failures.

The exception, response, HTTP status and kind stay as they are (the spec's
"non-streaming HTTP 500" is a target contract, not current behaviour); the
carrier's retry verdict is left for the classifier to consume. Every step is
error-contained: an unreadable response reads as "not a gateway failure" and
never breaks a model call.
"""

from __future__ import annotations

import logging
from typing import Any

from chrys.foundation.errors import iter_explicit_graph

from .carrier import GatewayFailure, attach, read
from .codes import is_gateway_code, is_unified_code_shape, is_unknown_unified_code, unified_code_of, verdict_for
from .outband import header_code

_detail_logger = logging.getLogger("aixcoding.detail.gateway_status")
"""File-only technical channel (ADR-0017): reaches a file on every surface."""

# Same bound as the translator's message preview: identify a failure, never a whole body.
_MAX_LOGGED_MESSAGE = 500


def attach_outband_failure(exc: BaseException) -> None:
    """Attach *exc*'s gateway carrier when the gateway answered it, else do nothing.

    A carrier already attached (an in-band translation ran first) is never
    overwritten: the first, more specific verdict wins.

    The LLM client wraps SDK failures in a ``ChatClientException`` (cause and
    inner exception kept on the explicit chain), so the gateway fields are read
    from the first explicit node that carries them. The carrier goes on both
    that node (``classify_error`` reads the retry verdict off ``signal.source``)
    and *exc* itself (``failure_facts`` reads the top-level exception).
    """
    try:
        if read(exc) is not None:
            return
        nodes = list(iter_explicit_graph(exc))
        for node in nodes:
            existing = read(node)
            if existing is not None:
                attach(exc, existing)
                return
        for node in nodes:
            found = _failure_for(node)
            if found is None:
                continue
            failure, code, numeric = found
            for target in (exc, node):
                if read(target) is None:
                    attach(target, failure)
            _detail_logger.warning(
                "网关带外失败挂载：status=%s code=%s errCode=%s traceId=%s",
                failure.status,
                failure.unified_code,
                failure.err_code or "-",
                failure.trace_id,
            )
            if is_unknown_unified_code(code):
                _detail_logger.warning("网关未知状态码：code=%s status=%s", code, numeric)
            return
    except Exception:
        _detail_logger.debug("网关带外挂载失败，异常保持原样", exc_info=True)


def install_stream_failure_hook(stream: Any) -> None:
    """Install the cleanup hook that carries the gateway code on a failed stream.

    A stream that dies while it is being opened (a real 4xx/5xx before the
    first SSE frame) carries no in-band frame to translate. The kernel records
    the failed pull's error on ``_stream_error`` and runs the cleanup hooks
    while it is still there, on the way to re-raising — the same timing
    upstream's response validation already relies on. The hook reads that
    error and attaches the carrier :func:`attach_outband_failure` would put on
    a non-streaming failure; it is idempotent, so an error that already carries
    an in-band carrier keeps it. Installed on every stream, with or without a
    trajectory trace (the exchange recorder only reports owned ones); anything
    that fails here is swallowed, because a display carrier must never change
    a model call.
    """
    try:
        from chrys.kernel import ResponseStream
        from chrys.kernel.instrumentation import _stream_error_of

        if not isinstance(stream, ResponseStream):
            return

        def _attach_stream_error() -> None:
            error = _stream_error_of(stream)
            if error is not None:
                attach_outband_failure(error)

        stream.with_cleanup_hook(_attach_stream_error)
    except Exception:
        # Degradation stays traceable (the install must never break a call,
        # but a silent feature loss would be undiagnosable).
        _detail_logger.debug("网关流失败钩子安装失败，流保持原样", exc_info=True)


def _failure_for(node: BaseException) -> tuple[GatewayFailure, str, int | None] | None:
    """The carrier, raw code and numeric status that *node* names, or ``None``."""
    response = getattr(node, "response", None)
    body = getattr(node, "body", None)
    code = header_code(getattr(response, "headers", None)) or _body_code(body)
    if code is None:
        return None
    status = getattr(node, "status_code", None)
    numeric = status if isinstance(status, int) and not isinstance(status, bool) else None
    if numeric is None:
        response_status = getattr(response, "status_code", None)
        if isinstance(response_status, int) and not isinstance(response_status, bool):
            numeric = response_status
    verdict = verdict_for(code, numeric)
    unified_code = verdict.unified_code or unified_code_of(code)
    return (
        GatewayFailure(
            status=verdict.status,
            err_code=verdict.err_code,
            trace_id=_trace_id(body),
            unified_code=unified_code,
            retryable=verdict.retryable,
        ),
        code,
        numeric,
    )


def _body_code(body: Any) -> str | None:
    """The 8-digit code the exception body names, when it names one.

    A well-formed unified code qualifies on its own. A legacy name does too only
    when the body carries the gateway's own contract markers (a numeric top-level
    ``code`` in the HTTP range or a ``traceId``): another provider's envelope may
    spell ``NETWORK_ERROR`` in ``error.code``, and reading that would let that
    provider's failure steer the gateway verdict.
    """
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    candidates = (error.get("code") if isinstance(error, dict) else None, body.get("code"))
    gateway_contract = _is_gateway_contract_body(body, error)
    for value in candidates:
        if not isinstance(value, str):
            continue
        if is_unified_code_shape(value):
            return value
        if gateway_contract and is_gateway_code(value):
            return value
    return None


def _is_gateway_contract_body(body: dict[str, Any], error: Any) -> bool:
    """Whether *body* carries the gateway's contract markers, not another provider's envelope."""
    code = body.get("code")
    if type(code) is int and 100 <= code <= 599:
        return True
    if isinstance(error, dict):
        trace_id = error.get("traceId")
        return isinstance(trace_id, str) and bool(trace_id)
    return False


def _trace_id(body: Any) -> str | None:
    """The gateway traceId of a contract-A body, when it names one."""
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    source = error if isinstance(error, dict) else body
    value = source.get("traceId")
    return value if isinstance(value, str) and value else None


__all__ = ["attach_outband_failure", "install_stream_failure_hook"]
