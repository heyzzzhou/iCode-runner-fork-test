# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Client-side adaptation of the gateway's unified status codes (spec: llm-telemetry-status).

The C-side LLM gateway reports every failed request with one unified numeric
status plus a string errCode, both on the wire (``stream_error`` frames, queue
rejections) and in its Chinese client-facing copy. Nothing upstream knows that
vocabulary, so this package owns it: it recognises a gateway failure carried by
a bare ``openai.APIError`` and translates it into a
:class:`~chrys.foundation.errors.ProviderResponseError` whose kind and retry
decision the classifier, the frontends and the ACP wire already understand.

Out-of-band failures (a real 4xx/5xx HTTP answer carrying the gateway's JSON
contract) are out of that translation's reach; :mod:`.outband` observes them for
the detail log and :mod:`.attach` copies the code onto the exception so the ACP
wire sees ``errorCode`` there too. Neither touches the response or the
classification.

Design and evidence: ``aixcoding/docs/batches/llm-status-code-v2/design.md``
(v2: 8-digit codes) and ``aixcoding/docs/batches/llm-status-code-adaptation/design.md``
(v1: the legacy errCode vocabulary).
"""

from __future__ import annotations

from .attach import attach_outband_failure, install_stream_failure_hook
from .carrier import CARRIER_ATTRIBUTE, GatewayFailure, read
from .codes import KNOWN_ERR_CODES, is_unified_code_shape, verdict_for
from .outband import OutbandGatewayObserver
from .translate import gateway_node, translate_gateway_failure, unified_code_of_body
from .tui_copy import append_unified_code

__all__ = [
    "CARRIER_ATTRIBUTE",
    "KNOWN_ERR_CODES",
    "GatewayFailure",
    "OutbandGatewayObserver",
    "append_unified_code",
    "attach_outband_failure",
    "gateway_node",
    "install_stream_failure_hook",
    "read",
    "retryable_rejection",
    "translate_gateway_failure",
    "unified_code_of_body",
    "verdict_for",
]


def retryable_rejection(legacy_code: str | None, raw: object) -> bool:
    """Whether a queue rejection keeps the retry card under the unified-code policy."""
    code = unified_code_of_body(raw) or legacy_code
    if code is not None and is_unified_code_shape(code):
        # Any well-formed unified code follows the prefix policy, including one not yet in the table.
        return verdict_for(code, None).retryable
    return code in KNOWN_ERR_CODES and verdict_for(code, None).retryable


def install_outband_observer() -> None:
    """Register the out-of-band observer as the process-wide HTTP policy.

    The interception framework holds a single policy slot and wraps the HTTP
    client factory idempotently, so re-registering is harmless. No other
    consumer registers a policy today; if one appears, registration must move
    to a composite policy instead of overwriting it.
    """
    from chrys.service.aixcoding.llm_call_interception import set_http_policy

    set_http_policy(OutbandGatewayObserver())
