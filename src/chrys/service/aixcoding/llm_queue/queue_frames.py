# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Gateway queue frames and the gateway's unified failures inside a Chat Completions stream.

The in-house gateway answers a queued request with SSE *named* events that the
OpenAI SDK parses as ordinary chunks: ``event:queue_status`` arrives with the
position in the chunk's extra fields and no choice content — null choices,
an empty array, or choices with empty deltas — and ``event:queue_rejected``
arrives as a bare ``openai.APIError`` carrying the gateway's error body. The
same is true of the gateway's unified ``stream_error`` end frame, whose error
body names a numeric status and an errCode. Neither is a completion chunk for
the caller:

* a position frame is not an answer — yielding it fails the stream as an
  invalid event — and the gateway's periodic position heartbeat is what keeps
  a queued connection open, so absorbing a frame also restarts the stall
  watchdog's idle timer. The release frame (``{"status":"RUNNING"}``,
  llm-status-code-adaptation) is absorbed the same way and announces the
  release to the frontends at once, before the first data chunk.
* the gateway's failures translate through
  ``gateway_status.translate_gateway_failure`` first (AIxCoding
  llm-status-code-adaptation): every errCode of its unified status-code spec
  becomes a ``ProviderResponseError`` with the mapped kind and retry decision —
  a full queue (``QUEUE_FULL``) stays retryable, the terminal queue rejections
  (``QUEUE_TIMEOUT`` / ``QUEUE_CANCELLED``) do not — and anything that is not
  a gateway failure is re-raised unchanged. A retried request that queues
  again announces itself through these same queue frames, so the frontends
  swap their retry notice for the queue position (design:
  llm-status-code-adaptation). Received means pushed (design v1.9 A3): a
  ``QUEUE_FULL`` refusal announces itself to the frontends too, before the
  raise hands the call to the wire retry lane, so a client that renders no
  retry notice still sees the queue state instead of a silent window. The
  timeline lines name the local moment each frame was received
  (:func:`queue_timestamp`, v1.9) so the ACP forward side's stamps can be
  joined against them.

Known diagnostic gap: a stream that carries only position frames and then ends
makes the caller report "ended without any events", because absorbed frames set
no data-chunk flag. The guard logs that case itself.

Design and evidence: ``aixcoding/docs/batches/model-queue-client/design.md``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from pydantic import BaseModel

from chrys.foundation.errors import ProviderResponseError
from chrys.kernel import report_wire_progress
from chrys.service.aixcoding.gateway_status import (
    gateway_node,
    read,
    translate_gateway_failure,
    unified_code_of_body,
)
from chrys.service.llm.chat_completions.reasoning import REASONING_FIELDS

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionChunk

logger = logging.getLogger(__name__)
_detail_logger = logging.getLogger("aixcoding.detail.llm_queue")
"""File-only technical channel (ADR-0017): unlike the module logger, it reaches
a file on every surface (CLI, TUI and ACP), at DETAIL level."""
_main_logger = logging.getLogger("aixcoding.llm_queue")
"""The user's log volume: queue waits, releases and refusals are plain-language events."""

TERMINAL_QUEUE_CODES: Final = frozenset({"QUEUE_TIMEOUT", "QUEUE_CANCELLED"})
"""Gateway queue rejection codes that a later attempt cannot fix."""

_QUEUE_STATUS_FIELDS: Final = ("position", "queueSize")
_QUEUE_RELEASE_FIELD: Final = "status"
_QUEUE_RELEASE_VALUE: Final = "RUNNING"


@dataclass(frozen=True, slots=True)
class QueueStatus:
    """One gateway queue report: a position while waiting, or the terminal rejection.

    ``position == RELEASED_POSITION`` says the queue let this request through:
    the gateway's explicit release frame (``{"status":"RUNNING"}``) or the
    first data chunk arrived, so a frontend showing a queue note must drop it
    (the turn may still wait later, for reasons that are not the queue).
    ``request_id`` names the request the gateway queued (the per-attempt
    ``Chrys-Request-Attempt-Id``); the guard leaves it ``None`` and the tracker
    fills it before the status reaches a frontend (design v1.4). ``rejected``
    names the queue's terminal refusal instead (design v1.6): the guard emits
    one such status before raising the translated error, carrying the
    gateway's own ``message`` and ``traceId`` for diagnostics. A rejection
    keeps ``position == RELEASED_POSITION`` so every frontend's release
    handling also clears its queue note.

    ``raw`` carries gateway-owned extension fields kept in ``model_extra`` for
    queue frames, or the original error-body dict for rejections. SDK-declared
    fields (such as ``choices``) are parsed separately and are not included;
    fields in ``raw`` reach ACP unchanged. ``None`` when no source body exists.
    """

    position: int
    queue_size: int
    request_id: str | None = None
    rejected: str | None = None
    reject_message: str | None = None
    trace_id: str | None = None
    raw: dict[str, Any] | None = None


RELEASED_POSITION: Final = -1
"""The position reported once, when the first data chunk ends the queue wait."""


def queue_timestamp() -> str:
    """The local wall-clock stamp the queue timeline lines carry (design v1.9).

    ISO-8601 with the local offset at millisecond precision, e.g.
    ``2026-12-03T15:04:05.123+08:00`` — the same clock ``logging``'s asctime
    reads, so a line's explicit stamp and its file-line time agree. The
    gateway's frames carry no time of their own, so this is the moment iCode
    received (or, on the forward side, sent) the frame.
    """
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def queue_position(chunk: object) -> QueueStatus | None:
    """The queue position *chunk* reports, or ``None`` when it is a data chunk.

    Queue frames carry no model output, whether ``choices`` is null, an empty
    array or a list of empty deltas. Text, calls, reasoning and finish reasons
    stay data chunks. Position and release frames keep the gateway's own fields
    in ``raw`` for the desktop wire contract.
    """
    choices = getattr(chunk, "choices", None)
    extra = getattr(chunk, "model_extra", None)
    if not isinstance(extra, dict):
        return None
    queue_fields_present = any(field in extra for field in _QUEUE_STATUS_FIELDS)
    release_candidate = extra.get(_QUEUE_RELEASE_FIELD) == _QUEUE_RELEASE_VALUE and not queue_fields_present
    if not queue_fields_present and not release_candidate:
        return None
    if not _is_frame_without_content(choices):
        if queue_fields_present:
            _log_unrecognised_queue_frame(chunk)
        return None
    if release_candidate:
        if getattr(chunk, "id", None) is not None or getattr(chunk, "usage", None) is not None:
            return None
        # The gateway's release frame: the queue ended, the data chunks follow.
        return QueueStatus(position=RELEASED_POSITION, queue_size=0, raw=dict(extra))
    position = extra.get(_QUEUE_STATUS_FIELDS[0])
    queue_size = extra.get(_QUEUE_STATUS_FIELDS[1])
    if (
        type(position) is not int
        or type(queue_size) is not int
        or getattr(chunk, "id", None) is not None
        or getattr(chunk, "usage", None) is not None
    ):
        _log_unrecognised_queue_frame(chunk)
        return None
    return QueueStatus(position=position, queue_size=queue_size, raw=dict(extra))


def _is_frame_without_content(choices: object) -> bool:
    """Whether a frame's choices carry no model output."""
    if choices is None or choices == []:
        return True
    if not isinstance(choices, list):
        return False
    for choice in choices:
        if getattr(choice, "finish_reason", None) is not None:
            return False
        if not _delta_is_empty(getattr(choice, "delta", None)):
            return False
    return True


def _delta_is_empty(delta: object | None) -> bool:
    """Whether a choice delta has no value but a role; unreadable deltas are not empty."""
    if delta is None:
        return True
    items: list[tuple[str, object]]
    if isinstance(delta, BaseModel):
        items = [(name, getattr(delta, name)) for name in type(delta).model_fields]
        items.extend((delta.model_extra or {}).items())
    else:
        try:
            items = list(vars(delta).items())
        except TypeError:
            return False
    for name, value in items:
        if name == "role":
            continue
        if name in REASONING_FIELDS and value is not None:
            # Even an empty reasoning value is a replay marker in the stream parser.
            return False
        if value is None or value == "" or value == [] or value == {}:
            continue
        return False
    return True


def _log_unrecognised_queue_frame(chunk: object) -> None:
    """Report a queue-shaped chunk the contract does not accept, without its text.

    Only field names, their shapes and the queue numbers are logged: a data
    chunk's ``choices`` can carry answer text, so its shape replaces its value.
    """
    choices = getattr(chunk, "choices", None)
    extra = getattr(chunk, "model_extra", None)
    position = extra.get(_QUEUE_STATUS_FIELDS[0]) if isinstance(extra, dict) else None
    queue_size = extra.get(_QUEUE_STATUS_FIELDS[1]) if isinstance(extra, dict) else None
    logger.warning(
        "无法识别的网关排队帧：choices=%s id=%r usage=%r position=%r queueSize=%r model_extra=%s；"
        "该帧不符合排队帧契约，按数据帧下传",
        _choice_shape(choices),
        getattr(chunk, "id", None),
        getattr(chunk, "usage", None),
        position,
        queue_size,
        _preview(extra),
    )
    _detail_logger.warning(
        "无法识别的网关排队帧：choices=%s id=%r usage=%r position=%r queueSize=%r model_extra=%s；按数据帧下传",
        _choice_shape(choices),
        getattr(chunk, "id", None),
        getattr(chunk, "usage", None),
        position,
        queue_size,
        _preview(extra),
    )


def _choice_shape(choices: object) -> str:
    """The shape of ``choices`` without its values (a data chunk carries answer text)."""
    if choices is None:
        return "null"
    if isinstance(choices, list):
        return f"list[{len(choices)}]"
    return type(choices).__name__


def _chunk_summary(chunk: object) -> str:
    """The SDK-parsed frame as the client sees it, bounded and without answer text."""
    return _preview(
        {
            "id": getattr(chunk, "id", None),
            "choices": _choice_shape(getattr(chunk, "choices", None)),
            "usage": getattr(chunk, "usage", None),
            "model_extra": getattr(chunk, "model_extra", None),
        }
    )


def _exception_summary(exc: BaseException) -> str:
    """The parsed gateway rejection: code, message, body and exception type."""
    return _preview(
        {
            "type": type(exc).__name__,
            "status_code": _field(
                exc, "status_code", lambda value: isinstance(value, int) and not isinstance(value, bool)
            ),
            "code": _string_field(exc, "code"),
            "message": _string_field(exc, "message"),
            "body": _body_dict(exc),
        }
    )


def _preview(value: object, limit: int = 500) -> str:
    """A bounded ``repr``: enough to identify a frame, never a whole stream."""
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}…"


async def guard_queue_frames(
    chunks: AsyncIterator[ChatCompletionChunk],
    *,
    on_status: Callable[[QueueStatus], Awaitable[None]] | None = None,
) -> AsyncIterator[ChatCompletionChunk]:
    """Yield the provider's chunks, absorbing the gateway's queue frames.

    A position frame is absorbed after restarting the enclosing stall watchdog;
    a gateway failure (its queue rejections and its unified ``stream_error``
    frame alike) translates through :func:`translate_gateway_failure` — a full
    queue stays retryable, a terminal queue rejection does not, and the
    translated error carries the gateway's own message. Everything that is not
    a gateway failure passes through untouched.

    ``on_status`` receives every absorbed position; it runs after the watchdog
    is restarted so a slow frontend never eats the stall budget, and its
    failure is logged rather than allowed to break the stream. Every absorbed
    frame is written to the detail file at INFO; position changes, release and
    refusal also reach the user's log volume.
    """
    iterator = chunks.__aiter__()
    absorbed = 0
    forwarded = 0
    released = False
    queued_at: float | None = None
    last_position: int | None = None
    while True:
        try:
            chunk = await anext(iterator)
        except StopAsyncIteration:
            if absorbed and not forwarded:
                message = "网关发送了 %d 个排队帧但没有数据帧，流在没有回答的情况下结束"
                logger.info(message, absorbed)
                _detail_logger.info(message, absorbed)
            return
        except Exception as exc:
            body = _body_dict(exc)
            # AIxCoding gateway status: unified gateway failures translate first (src/chrys/service/aixcoding/gateway_status)
            gateway = translate_gateway_failure(exc)
            if gateway is not None:
                legacy_code, unified_code = _failure_codes(gateway, body)
                queue_code = legacy_code or gateway.code
                code_label = _code_label(legacy_code, unified_code)
                if queue_code == "QUEUE_CANCELLED":
                    _main_logger.info("模型排队已取消（%s）", code_label)
                elif queue_code in {"QUEUE_TIMEOUT", "QUEUE_FULL"}:
                    _main_logger.info(
                        "模型排队被拒绝（%s）：%s",
                        code_label,
                        _string_field(exc, "message") or queue_code,
                    )
                if queue_code == "QUEUE_TIMEOUT":
                    # The frontends learn the refusal before the error ends the turn;
                    # a user-cancelled request (QUEUE_CANCELLED) needs no notice.
                    await _notify(
                        on_status,
                        QueueStatus(
                            position=RELEASED_POSITION,
                            queue_size=0,
                            rejected=queue_code,
                            reject_message=_string_field(exc, "message"),
                            trace_id=_trace_id(exc),
                            raw=body,
                        ),
                    )
                if queue_code == "QUEUE_FULL":
                    # Received means pushed (owner decision 2026-12-03, design v1.9
                    # A3): the wire lane backs off next, and a frontend that shows
                    # no retry notice would otherwise sit silent for the whole
                    # window. Same shape as the QUEUE_TIMEOUT notice; every
                    # attempt's refusal goes out (the ACP rejection branch never
                    # dedupes), and a user-cancelled request stays unnotified.
                    await _notify(
                        on_status,
                        QueueStatus(
                            position=RELEASED_POSITION,
                            queue_size=0,
                            rejected=queue_code,
                            reject_message=_string_field(exc, "message"),
                            trace_id=_trace_id(exc),
                            raw=body,
                        ),
                    )
                    _detail_logger.info(
                        "网关队列已满（%s），交由 wire 重试通道退避；响应解析：%s",
                        code_label,
                        _exception_summary(exc),
                    )
                else:
                    code = unified_code or queue_code
                    if unified_code:
                        err_code = legacy_code if legacy_code and legacy_code != code else "-"
                        message = "网关统一状态码失败：code=%s errCode=%s retryable=%s"
                        logger.info(message, code, err_code, gateway.retryable)
                        _detail_logger.info(
                            "网关统一状态码失败：code=%s errCode=%s retryable=%s，响应解析：%s",
                            code,
                            err_code,
                            gateway.retryable,
                            _exception_summary(exc),
                        )
                    else:
                        message = "网关统一状态码失败：code=%s retryable=%s"
                        logger.info(message, code, gateway.retryable)
                        _detail_logger.info(
                            "网关统一状态码失败：code=%s retryable=%s，响应解析：%s",
                            code,
                            gateway.retryable,
                            _exception_summary(exc),
                        )
                raise gateway from exc
            terminal = terminal_queue_rejection(exc)
            if terminal is None:
                if _string_field(exc, "code") == "QUEUE_FULL":
                    _detail_logger.info(
                        "网关队列已满（QUEUE_FULL），交由 wire 重试通道退避；响应解析：%s",
                        _exception_summary(exc),
                    )
                raise
            if terminal.code == "QUEUE_TIMEOUT":
                # The frontends learn the refusal before the error ends the turn;
                # a user-cancelled request (QUEUE_CANCELLED) needs no notice.
                await _notify(
                    on_status,
                    QueueStatus(
                        position=RELEASED_POSITION,
                        queue_size=0,
                        rejected=terminal.code,
                        reject_message=_string_field(exc, "message"),
                        trace_id=_trace_id(exc),
                        raw=body,
                    ),
                )
            legacy_code, unified_code = _failure_codes(terminal, body, terminal.code)
            code_label = _code_label(legacy_code, unified_code)
            if terminal.code == "QUEUE_CANCELLED":
                _main_logger.info("模型排队已取消（%s）", code_label)
            else:
                _main_logger.info(
                    "模型排队被拒绝（%s）：%s",
                    code_label,
                    _string_field(exc, "message") or terminal.code,
                )
            if unified_code:
                message = "网关拒绝排队请求：code=%s retryable=False 8位码=%s"
                logger.info(message, terminal.code, unified_code)
                _detail_logger.info(message + "，响应解析：%s", terminal.code, unified_code, _exception_summary(exc))
            else:
                message = "网关拒绝排队请求：code=%s retryable=False"
                logger.info(message, terminal.code)
                _detail_logger.info(message + "，响应解析：%s", terminal.code, _exception_summary(exc))
            raise terminal from exc
        status = queue_position(chunk)
        if status is None:
            if absorbed and not forwarded and not released:
                # The queue let this request through: tell the frontends once.
                released = True
                message = "网关已放行排队请求（此前收到 %d 个排队帧）"
                logger.info(message, absorbed)
                if queued_at is not None:
                    waited = time.monotonic() - queued_at
                    _detail_logger.info("网关排队等待 %.1f 秒后放行", waited)
                    _main_logger.info("模型排队已放行，等待 %.1f 秒", waited)
                _detail_logger.debug("排队放行后收到首个数据帧：%s", _chunk_summary(chunk))
                await _notify(on_status, QueueStatus(position=RELEASED_POSITION, queue_size=0))
            forwarded += 1
            yield chunk
            continue
        absorbed += 1
        if status.position == RELEASED_POSITION:
            # The gateway's explicit release frame ({"status":"RUNNING"}): the
            # same notice the first data chunk gives, only earlier — the queue
            # note drops on the release signal, before the answer starts
            # (owner decision: opening-assessment option B). Announced once;
            # the data chunks that follow re-check the flag.
            if not released:
                released = True
                message = "网关已放行排队请求（RUNNING 放行帧，此前收到 %d 个排队帧）"
                logger.info(message, absorbed - 1)
                if queued_at is not None:
                    waited = time.monotonic() - queued_at
                    _detail_logger.info("网关排队等待 %.1f 秒后放行（RUNNING 帧）", waited)
                    _main_logger.info("模型排队已放行，等待 %.1f 秒", waited)
                _detail_logger.info("网关放行帧（解析后）：%s（接收时间=%s）", _chunk_summary(chunk), queue_timestamp())
                report_wire_progress()
                await _notify(on_status, status)
            else:
                _detail_logger.debug("网关重复放行帧已忽略：%s", _chunk_summary(chunk))
            continue
        if absorbed == 1:
            queued_at = time.monotonic()
            _detail_logger.info("网关排队帧（解析后）：%s（接收时间=%s）", _chunk_summary(chunk), queue_timestamp())
        else:
            # Keep each heartbeat at INFO so the wait can be reconstructed from the file.
            _detail_logger.info(
                "网关排队心跳：position=%d queueSize=%d（第 %d 帧，接收时间=%s），解析后：%s",
                status.position,
                status.queue_size,
                absorbed,
                queue_timestamp(),
                _chunk_summary(chunk),
            )
        if status.position != last_position:
            last_position = status.position
            logger.info("网关排队：position=%d queueSize=%d", status.position, status.queue_size)
            _main_logger.info("模型请求量大，排队约 %d 人（队列共 %d 人）", status.position, status.queue_size)
        else:
            logger.debug(
                "网关排队心跳：position=%d queueSize=%d（第 %d 帧）", status.position, status.queue_size, absorbed
            )
        report_wire_progress()
        await _notify(on_status, status)


async def _notify(
    on_status: Callable[[QueueStatus], Awaitable[None]] | None,
    status: QueueStatus,
) -> None:
    """Hand one status to the frontend; a broken frontend never breaks the stream."""
    if on_status is None:
        return
    try:
        await on_status(status)
    except Exception:
        message = "排队状态回调失败，前端将看不到本次排队更新"
        logger.warning(message, exc_info=True)
        _detail_logger.warning(message, exc_info=True)


def terminal_queue_rejection(exc: BaseException) -> ProviderResponseError | None:
    """The translated failure for a terminal queue rejection, else ``None``."""
    code = _string_field(exc, "code")
    if code not in TERMINAL_QUEUE_CODES:
        return None
    message = _string_field(exc, "message") or f"网关排队拒绝了该请求（{code}）"
    return ProviderResponseError(code, message, retryable=False)


def _reading_node(exc: BaseException) -> BaseException:
    """The one node the guard reads gateway fields from.

    ``gateway_status.gateway_node`` picks it: the first explicit node whose body
    names a gateway code — the node ``translate_gateway_failure`` translates — or
    *exc* itself when the chain names none, which keeps a non-gateway failure
    reading what it read before (except that ``_exception_summary`` now accepts
    only a non-bool integer as ``status_code``).
    """
    node = gateway_node(exc)
    return exc if node is None else node


def _field(exc: BaseException, name: str, accept: Callable[[object], bool]) -> Any:
    """The reading node's *name* attribute when *accept* takes it, else ``None``."""
    try:
        value = getattr(_reading_node(exc), name, None)
    except Exception:
        return None
    return value if accept(value) else None


def _string_field(exc: BaseException, name: str) -> str | None:
    return _field(exc, name, lambda value: isinstance(value, str))


def _body_dict(exc: BaseException) -> dict[str, Any] | None:
    """The gateway's own body dict an exception carries, for verbatim forwarding."""
    return _field(exc, "body", lambda value: isinstance(value, dict))


def _trace_id(exc: BaseException) -> str | None:
    """The gateway rejection body's ``traceId``, when the exception carries the body."""
    body = _body_dict(exc)
    if body is None:
        return None
    value = body.get("traceId")
    return value if isinstance(value, str) and value else None


def _failure_codes(
    exc: BaseException, body: dict[str, Any] | None, fallback: str | None = None
) -> tuple[str | None, str | None]:
    """The failure's (legacy, 8-digit) codes for logs that must keep both."""
    carrier = read(exc)
    if carrier is not None:
        return carrier.err_code or None, carrier.unified_code
    code = fallback or _string_field(exc, "code")
    if code is None and isinstance(body, dict):
        value = body.get("code")
        code = value if isinstance(value, str) else None
    return code, unified_code_of_body(body)


def _code_label(legacy: str | None, unified: str | None) -> str:
    """One log token carrying the old code and, when different, the new 8-digit one."""
    if legacy and unified and legacy != unified:
        return f"{legacy} / {unified}"
    return legacy or unified or "-"
