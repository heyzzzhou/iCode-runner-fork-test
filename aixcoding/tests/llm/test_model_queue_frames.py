# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the gateway model-queue guard (model-queue-client).

The stream cases drive the production client over ``httpx.MockTransport`` so the
SDK's own SSE decoding runs for real; the guard cases feed the guarded iterator
directly. Nothing mocks the SDK's framing, which is where the whole risk of this
customization lives.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest

QUEUE_STATUS = 'event:queue_status\ndata:{"position":%d,"queueSize":%d}'
QUEUE_STATUS_EMPTY_CHOICES = 'event:queue_status\ndata:{"choices":[],"position":%d,"queueSize":%d}'
QUEUE_STATUS_EMPTY_DELTA = (
    'event:queue_status\ndata:{"choices":[{"index":0,"delta":{},"finish_reason":null}],"position":%d,"queueSize":%d}'
)
QUEUE_FRAMES = (QUEUE_STATUS, QUEUE_STATUS_EMPTY_CHOICES, QUEUE_STATUS_EMPTY_DELTA)
QUEUE_FRAME_IDS = ("null-choices", "empty-choices", "empty-delta")
QUEUE_RELEASE = 'event:queue-status\ndata:{"status":"RUNNING"}'
CHUNK = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[{"index":0,"delta":{"content":"%s"},"finish_reason":null}]}'
)
USAGE = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}'
)


def _sse(*frames: str) -> bytes:
    return "".join(f"{frame}\n\n" for frame in frames).encode()


async def _client(body: bytes, *, observer: Any = None) -> Any:
    import httpx

    from chrys.service.llm.chat_completions.client import ChatCompletionsClient
    from chrys.service.llm.clients import _build_openai_sdk_client

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body)

    sdk = _build_openai_sdk_client(
        api_key="test-key",
        base_url="http://llm.test/v1",
        timeout=5.0,
        max_retries=0,
        default_headers=None,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return ChatCompletionsClient(model="m", sdk_client=sdk, observer=observer)


async def _updates(client: Any) -> list[Any]:
    from chrys.kernel import Message

    stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
    return [update async for update in stream]


async def _run(body: bytes) -> tuple[list[Any], list[Any]]:
    """The stream updates and queue statuses reported for a real SDK-parsed body."""
    from chrys.service.llm.observer import WireCallObserver

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    client = await _client(body, observer=WireCallObserver(on_queue_status=on_status))
    try:
        return await _updates(client), statuses
    finally:
        await client.aclose()


def _text(updates: list[Any]) -> str:
    return "".join(update.text or "" for update in updates)


def _api_error(code: str, message: str = "gateway rejected the request") -> BaseException:
    import httpx
    from openai import APIError

    return APIError(
        message,
        request=httpx.Request("POST", "http://llm.test/v1/chat/completions"),
        body={"code": code, "message": message, "traceId": "trace-1"},
    )


def _api_error_body(body: dict[str, Any], message: str = "gateway rejected the request") -> BaseException:
    import httpx
    from openai import APIError

    return APIError(
        message,
        request=httpx.Request("POST", "http://llm.test/v1/chat/completions"),
        body=body,
    )


async def _failing(exc: BaseException) -> AsyncIterator[Any]:
    raise exc
    yield  # pragma: no cover - an async generator needs a yield to be one


def _queue_chunk(position: int, queue_size: int) -> Any:
    return SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"position": position, "queueSize": queue_size},
    )


def _release_chunk() -> Any:
    return SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"status": "RUNNING"},
    )


def _data_chunk(text: str) -> Any:
    return SimpleNamespace(choices=[], id=None, usage=None, model_extra={"content": text})


async def test_queue_status_frames_do_not_break_the_stream() -> None:
    """A position frame is absorbed: the queued stream still returns its answer."""
    client = await _client(_sse(QUEUE_STATUS % (2, 5), CHUNK % "hi", "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert "".join(update.text or "" for update in updates) == "hi"


async def test_release_frame_does_not_break_the_stream() -> None:
    """The gateway's ``{"status":"RUNNING"}`` release frame is absorbed, not a data chunk.

    The gateway sends it between the last position frame and the first data
    chunk; before the release frame was a contract member it failed the stream
    as ``choices is NoneType``.
    """
    client = await _client(_sse(QUEUE_STATUS % (2, 5), QUEUE_RELEASE, CHUNK % "hi", "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert "".join(update.text or "" for update in updates) == "hi"


async def test_release_frame_announces_the_release_exactly_once() -> None:
    """The release frame releases at once; the first data chunk adds no second release."""
    from chrys.service.aixcoding.llm_queue import RELEASED_POSITION, guard_queue_frames

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _release_chunk()
        yield _data_chunk("hi")

    forwarded = [chunk async for chunk in guard_queue_frames(chunks(), on_status=on_status)]

    assert len(forwarded) == 1
    assert [status.position for status in statuses] == [2, RELEASED_POSITION]
    assert statuses[1].raw == {"status": "RUNNING"}


async def test_queue_frames_carry_the_gateway_body_verbatim() -> None:
    """Position and release frames keep the gateway's own body for the ACP wire."""
    from chrys.service.aixcoding.llm_queue import RELEASED_POSITION, queue_position

    queued = queue_position(_queue_chunk(2, 5))
    release = queue_position(_release_chunk())

    assert queued is not None
    assert (queued.position, queued.queue_size) == (2, 5)
    assert queued.raw == {"position": 2, "queueSize": 5}
    assert release is not None
    assert release.position == RELEASED_POSITION
    assert release.raw == {"status": "RUNNING"}


async def test_queue_status_frames_keep_usage() -> None:
    """Absorbed frames do not disturb the usage chunk that follows the answer."""
    client = await _client(_sse(QUEUE_STATUS % (0, 2), CHUNK % "hi", USAGE, "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert any(content.type == "usage" for update in updates for content in update.contents)


async def test_chunk_without_queue_fields_is_still_invalid() -> None:
    """The guard is not a general sink: an unexplained ``choices: null`` still fails."""
    from chrys.kernel.exceptions import ChatClientException, ChatClientInvalidResponseException

    client = await _client(_sse('data: {"position":2}', "data: [DONE]"))
    try:
        with pytest.raises(ChatClientException) as caught:
            await _updates(client)
    finally:
        await client.aclose()

    assert isinstance(caught.value.args[1], ChatClientInvalidResponseException)


async def test_terminal_queue_codes_are_not_retryable() -> None:
    """``QUEUE_TIMEOUT`` / ``QUEUE_CANCELLED`` become a terminal provider failure."""
    from chrys.foundation.errors import ProviderResponseError, is_retryable
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    for code in ("QUEUE_TIMEOUT", "QUEUE_CANCELLED"):
        error = _api_error(code)
        with pytest.raises(ProviderResponseError) as caught:
            async for _ in guard_queue_frames(_failing(error)):
                pass
        translated = caught.value
        assert translated.retryable is False
        assert translated.__cause__ is error
        assert is_retryable(translated) is False


async def test_queue_full_translates_but_stays_retryable() -> None:
    """``QUEUE_FULL`` becomes a typed rate-limit failure the wire retry lane still backs off."""
    from chrys.foundation.errors import ProviderResponseError, is_retryable
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.gateway_status import read
    from chrys.service.aixcoding.llm_queue import RELEASED_POSITION, guard_queue_frames

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    error = _api_error("QUEUE_FULL")
    with pytest.raises(ProviderResponseError) as caught:
        async for _ in guard_queue_frames(_failing(error), on_status=on_status):
            pass

    translated = caught.value
    assert translated.retryable is True
    assert is_retryable(translated) is True
    assert translated.kind is ErrorKind.RATE_LIMITED
    carrier = read(translated)
    assert carrier is not None
    assert carrier.status == 429
    # Received means pushed (v1.9 A3): the refusal reaches the frontends before
    # the raise hands the call to the wire retry lane.
    assert [(status.position, status.rejected) for status in statuses] == [(RELEASED_POSITION, "QUEUE_FULL")]
    refusal = statuses[0]
    assert refusal.reject_message == "gateway rejected the request"
    assert refusal.trace_id == "trace-1"
    assert refusal.raw == {"code": "QUEUE_FULL", "message": "gateway rejected the request", "traceId": "trace-1"}


async def test_queue_rejection_translates_through_chat_client_wrapper() -> None:
    """The LLM client wraps SDK failures; the guard still reads the gateway body through the chain."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.kernel.exceptions import ChatClientException
    from chrys.service.aixcoding.gateway_status import read
    from chrys.service.aixcoding.llm_queue import RELEASED_POSITION, guard_queue_frames

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    inner = _api_error("QUEUE_FULL")
    wrapped = ChatClientException("Chat Completions request failed", inner_exception=inner)
    wrapped.__cause__ = inner

    with pytest.raises(ProviderResponseError) as caught:
        async for _ in guard_queue_frames(_failing(wrapped), on_status=on_status):
            pass

    translated = caught.value
    assert translated.retryable is True
    assert translated.__cause__ is wrapped
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.retryable) == (
        429,
        "QUEUE_FULL",
        None,
        True,
    )
    assert [(status.position, status.rejected) for status in statuses] == [(RELEASED_POSITION, "QUEUE_FULL")]
    refusal = statuses[0]
    assert refusal.reject_message == "gateway rejected the request"
    assert refusal.trace_id == "trace-1"
    assert refusal.raw == {"code": "QUEUE_FULL", "message": "gateway rejected the request", "traceId": "trace-1"}


def test_terminal_queue_rejection_reads_through_chat_client_wrapper() -> None:
    from chrys.kernel.exceptions import ChatClientException
    from chrys.service.aixcoding.llm_queue import terminal_queue_rejection

    inner = _api_error("QUEUE_TIMEOUT")
    wrapped = ChatClientException("Chat Completions request failed", inner_exception=inner)
    wrapped.__cause__ = inner

    terminal = terminal_queue_rejection(wrapped)

    assert terminal is not None
    assert (terminal.code, terminal.provider_message, terminal.retryable) == (
        "QUEUE_TIMEOUT",
        "gateway rejected the request",
        False,
    )


async def test_non_queue_error_passes_through_the_guard_unchanged() -> None:
    """A stream error outside the gateway's errCode family keeps its own classification."""
    from chrys.foundation.errors import is_retryable
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    error = _api_error("server_error")
    with pytest.raises(BaseException) as caught:
        async for _ in guard_queue_frames(_failing(error)):
            pass

    assert caught.value is error
    assert is_retryable(caught.value) is is_retryable(error)


async def test_wrapped_non_queue_error_still_passes_through_the_guard_unchanged() -> None:
    """Reading through the wrapper chain must not turn a non-gateway failure into a queue rejection."""
    from chrys.kernel.exceptions import ChatClientException
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    inner = _api_error("server_error")
    wrapped = ChatClientException("Chat Completions request failed", inner_exception=inner)
    wrapped.__cause__ = inner

    with pytest.raises(BaseException) as caught:
        async for _ in guard_queue_frames(_failing(wrapped)):
            pass

    assert caught.value is wrapped


async def test_guard_reads_one_gateway_node_on_a_multi_node_chain() -> None:
    """A non-gateway body above the gateway one must not leak into the notification."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    inner_body = {"code": "QUEUE_FULL", "message": "queue is full", "traceId": "inner-trace"}
    inner = _api_error_body(inner_body, "inner message")
    outer = _api_error_body({"code": 400, "message": "outer said no", "traceId": "outer-trace"}, "outer message")
    outer.__cause__ = inner

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    with pytest.raises(ProviderResponseError) as caught:
        async for _ in guard_queue_frames(_failing(outer), on_status=on_status):
            pass

    assert caught.value.retryable is True
    refusal = statuses[0]
    assert (refusal.rejected, refusal.reject_message, refusal.trace_id, refusal.raw) == (
        "QUEUE_FULL",
        "inner message",
        "inner-trace",
        inner_body,
    )


async def test_a_node_whose_body_attribute_raises_is_skipped() -> None:
    """One unreadable node on the chain does not hide the gateway node below it."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    class _UnreadableBody(Exception):
        @property
        def body(self) -> Any:
            raise RuntimeError("boom")

    inner = _api_error("QUEUE_FULL")
    outer = _UnreadableBody("outer")
    outer.__cause__ = inner

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    with pytest.raises(ProviderResponseError) as caught:
        async for _ in guard_queue_frames(_failing(outer), on_status=on_status):
            pass

    assert caught.value.retryable is True
    assert (statuses[0].rejected, statuses[0].trace_id) == ("QUEUE_FULL", "trace-1")


async def test_an_unwalkable_chain_leaves_the_failure_unchanged() -> None:
    """A chain the walk cannot read must not replace the original failure with a new one."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    class _UnreadableStatus(Exception):
        @property
        def status_code(self) -> int:
            raise RuntimeError("boom")

    inner = _api_error("QUEUE_FULL")
    outer = _UnreadableStatus("outer")
    outer.__cause__ = inner

    with pytest.raises(BaseException) as caught:
        async for _ in guard_queue_frames(_failing(outer)):
            pass

    assert caught.value is outer


async def test_queue_status_heartbeat_restarts_the_stall_watchdog() -> None:
    """Every absorbed position frame reports wire progress, as the watchdog expects."""
    from chrys.kernel.client import wire_progress_scope
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 3)
        yield _queue_chunk(1, 2)
        yield _data_chunk("hi")

    reports: list[int] = []
    with wire_progress_scope(lambda: reports.append(1)):
        forwarded = [chunk async for chunk in guard_queue_frames(chunks())]

    assert len(reports) == 2
    assert len(forwarded) == 1


async def test_queue_position_and_release_are_logged(caplog: pytest.LogCaptureFixture) -> None:
    """An intranet run can tell a queue from a silent stream: arrival and release are logged."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(1, 4)
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]

    assert "网关排队：position=2 queueSize=5" in caplog.text
    assert "网关已放行排队请求（此前收到 2 个排队帧）" in caplog.text


async def test_queue_frame_payload_is_logged(detail_records: list[logging.LogRecord]) -> None:
    """The received frame's parsed shape and extra fields are visible, not only the numbers."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    chunk = SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"position": 2, "queueSize": 5, "traceId": "t-1"},
    )

    async def chunks() -> AsyncIterator[Any]:
        yield chunk
        yield _data_chunk("hi")

    _ = [item async for item in guard_queue_frames(chunks())]

    messages = [record.getMessage() for record in detail_records]
    assert any("网关排队帧（解析后）" in message and "traceId" in message for message in messages)
    assert any("网关排队等待" in message for message in messages)
    assert any("排队放行后收到首个数据帧" in message for message in messages)


async def test_rejection_body_is_logged(detail_records: list[logging.LogRecord]) -> None:
    """A terminal rejection logs the parsed gateway body, including its traceId."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT"))):
            pass

    messages = [record.getMessage() for record in detail_records]
    assert any("响应解析" in message and "trace-1" in message for message in messages)


async def test_queue_status_lines_carry_reception_timestamp(detail_records: list[logging.LogRecord]) -> None:
    """The tracker's first-frame and release lines and the guard's heartbeat line name the moment received.

    v1.9: the stamps land in the detail volume as ISO-8601 with the local
    offset, so the ACP forward side's stamps join against them.
    """
    from datetime import datetime

    from chrys.service.aixcoding.llm_queue import QueueRequestTracker, guard_queue_frames

    tracker = QueueRequestTracker(request_id="rid-1", model="m", endpoint=None, token="k")

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(1, 4)
        yield _release_chunk()
        yield _data_chunk("hi")

    forwarded = [chunk async for chunk in guard_queue_frames(chunks(), on_status=tracker.observing(None))]
    assert len(forwarded) == 1

    stamped: set[str] = set()
    for record in detail_records:
        message = record.getMessage()
        for marker in ("网关排队：position=", "网关排队心跳：position=", "网关已放行排队请求（request_id="):
            if marker not in message:
                continue
            assert "接收时间=" in message
            stamp = message.split("接收时间=")[1].split("）")[0]
            assert datetime.fromisoformat(stamp).utcoffset() is not None
            stamped.add(marker)
    assert stamped == {"网关排队：position=", "网关排队心跳：position=", "网关已放行排队请求（request_id="}


async def test_guard_lines_stamp_the_first_frame_and_release(detail_records: list[logging.LogRecord]) -> None:
    """Without a tracker the guard's own first-frame and release lines still name the moment (v1.9).

    The tracker's stamped lines only exist once a request armed it; a surface that
    never installs the tracking hooks must still satisfy "每帧一行显式本地时间".
    """
    from datetime import datetime

    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _release_chunk()
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]

    messages = [record.getMessage() for record in detail_records]
    for marker in ("网关排队帧（解析后）：", "网关放行帧（解析后）："):
        line = next(message for message in messages if marker in message)
        assert "接收时间=" in line
        stamp = line.split("接收时间=")[1].split("）")[0]
        assert datetime.fromisoformat(stamp).utcoffset() is not None


async def test_rejection_line_carries_reception_timestamp(detail_records: list[logging.LogRecord]) -> None:
    """The tracker's rejection line names the moment the refusal arrived (v1.9)."""
    from datetime import datetime

    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import QueueRequestTracker, guard_queue_frames

    tracker = QueueRequestTracker(request_id="rid-1", model="m", endpoint=None, token="k")

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT")), on_status=tracker.observing(None)):
            pass

    line = next(record.getMessage() for record in detail_records if "网关拒绝排队请求" in record.getMessage())
    assert "request_id=rid-1" in line
    stamp = line.split("接收时间=")[1].split("）")[0]
    assert datetime.fromisoformat(stamp).utcoffset() is not None


async def test_queue_frame_logs_name_the_request_id(detail_records: list[logging.LogRecord]) -> None:
    """The file-only detail channel ties both transitions to the gateway's request id."""
    from chrys.service.aixcoding.llm_queue import QueueRequestTracker, QueueStatus
    from chrys.service.aixcoding.llm_queue.queue_frames import RELEASED_POSITION

    tracker = QueueRequestTracker(
        request_id="rid", model="m", endpoint="http://h/api/v3/chat/completions/cancel", token="k"
    )
    observe = tracker.observing(None)
    await observe(QueueStatus(position=2, queue_size=5))
    await observe(QueueStatus(position=RELEASED_POSITION, queue_size=0))

    messages = [record.getMessage() for record in detail_records]
    assert any("position=2 queueSize=5" in message and "request_id=rid" in message for message in messages)
    assert any("已放行排队请求" in message and "request_id=rid" in message for message in messages)


@pytest.mark.parametrize(
    "chunk",
    [
        SimpleNamespace(choices=None, id="chatcmpl-x", usage=None, model_extra={"position": 2, "queueSize": 5}),
        SimpleNamespace(
            choices=[SimpleNamespace(index=0, delta=SimpleNamespace(content="hi"), finish_reason=None)],
            id=None,
            usage=None,
            model_extra={"position": 2, "queueSize": 5},
        ),
    ],
    ids=["has-an-id", "carries-text"],
)
def test_unrecognised_queue_shape_is_reported(chunk: Any, caplog: pytest.LogCaptureFixture) -> None:
    """A frame that carries queue fields but fails the contract names why the queue is not shown."""
    from chrys.service.aixcoding.llm_queue import queue_position

    caplog.set_level(logging.WARNING, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    assert queue_position(chunk) is None
    assert "无法识别的网关排队帧" in caplog.text
    assert "position=2" in caplog.text


async def test_terminal_rejection_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    """The translation to a non-retryable failure is visible, not just the final UI message."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT"))):
            pass

    assert "code=QUEUE_TIMEOUT retryable=False" in caplog.text


async def test_queue_full_is_reported_in_the_detail_channel(
    detail_records: list[logging.LogRecord],
) -> None:
    """``QUEUE_FULL`` stays retryable, and the detail log says the retry lane will back off."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_FULL"))):
            pass

    assert any("QUEUE_FULL" in record.getMessage() for record in detail_records)


async def test_queue_full_logs_both_codes(
    caplog: pytest.LogCaptureFixture,
    detail_records: list[logging.LogRecord],
) -> None:
    """A v2 frame keeps the old queue branch and writes both codes to main and detail logs."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="aixcoding.llm_queue")
    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    body = {
        "error_code": "S00QQ001",
        "err_code": "QUEUE_FULL",
        "code": 429,
        "message": "模型排队已满，请稍后重试",
        "traceId": "trace-1",
    }
    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error_body(body)), on_status=on_status):
            pass

    main_messages = [record.getMessage() for record in caplog.records if record.name == "aixcoding.llm_queue"]
    detail_messages = [record.getMessage() for record in detail_records]
    assert any("QUEUE_FULL" in message and "S00QQ001" in message for message in main_messages)
    assert any("QUEUE_FULL" in message and "S00QQ001" in message for message in detail_messages)
    assert statuses and statuses[0].rejected == "QUEUE_FULL"


async def test_terminal_rejection_logs_both_codes(
    caplog: pytest.LogCaptureFixture,
    detail_records: list[logging.LogRecord],
) -> None:
    """A v2 queue timeout keeps the old rejection line and appends the 8-digit code."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="chrys.service.aixcoding.llm_queue.queue_frames")
    caplog.set_level(logging.INFO, logger="aixcoding.llm_queue")
    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    body = {
        "error_code": "S00QQ002",
        "err_code": "QUEUE_TIMEOUT",
        "code": 408,
        "message": "queue wait expired",
        "traceId": "trace-1",
    }
    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error_body(body)), on_status=on_status):
            pass

    module_messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "chrys.service.aixcoding.llm_queue.queue_frames"
    ]
    main_messages = [record.getMessage() for record in caplog.records if record.name == "aixcoding.llm_queue"]
    detail_messages = [record.getMessage() for record in detail_records]
    assert any("code=S00QQ002 errCode=QUEUE_TIMEOUT retryable=True" in message for message in module_messages)
    assert any("QUEUE_TIMEOUT" in message and "S00QQ002" in message for message in main_messages)
    assert any("QUEUE_TIMEOUT" in message and "S00QQ002" in message for message in detail_messages)
    assert statuses and statuses[0].rejected == "QUEUE_TIMEOUT"


async def test_unavailable_customization_falls_back_to_the_plain_stream(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A broken customization import must not take the upstream stream down with it."""
    import sys

    from chrys.kernel.exceptions import ChatClientException, ChatClientInvalidResponseException

    monkeypatch.setitem(sys.modules, "chrys.service.aixcoding.llm_queue", None)
    client = await _client(_sse(QUEUE_STATUS % (1, 2), CHUNK % "hi", "data: [DONE]"))
    try:
        with pytest.raises(ChatClientException) as caught:
            await _updates(client)
    finally:
        await client.aclose()

    # The fallback keeps the original stream: the first queue frame fails it as
    # an invalid event, not as the import error the guard swallowed.
    assert isinstance(caught.value.args[1], ChatClientInvalidResponseException)


@pytest.mark.parametrize("frame", QUEUE_FRAMES, ids=QUEUE_FRAME_IDS)
async def test_queue_frame_shapes_do_not_break_the_stream(frame: str) -> None:
    """Null, empty choices and empty deltas are all absorbed as queue frames."""
    client = await _client(_sse(frame % (2, 5), frame % (1, 4), CHUNK % "hi", USAGE, "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert _text(updates) == "hi"
    assert any(content.type == "usage" for update in updates for content in update.contents)


@pytest.mark.parametrize(
    "choices",
    [
        None,
        [],
        [SimpleNamespace(index=0, delta=None, finish_reason=None)],
        [SimpleNamespace(index=0, delta=SimpleNamespace(role="assistant", content=""), finish_reason=None)],
        [SimpleNamespace(index=0, delta=SimpleNamespace(content=None, tool_calls=None), finish_reason=None)],
    ],
    ids=["null", "empty-array", "no-delta", "role-only", "empty-fields"],
)
def test_queue_frame_is_recognised_by_what_it_carries(choices: Any) -> None:
    """Position frames are identified by absent model output, not a null-only shape."""
    from chrys.service.aixcoding.llm_queue import queue_position

    chunk = SimpleNamespace(choices=choices, id=None, usage=None, model_extra={"position": 2, "queueSize": 5})

    status = queue_position(chunk)

    assert status is not None
    assert (status.position, status.queue_size) == (2, 5)


async def test_empty_reasoning_delta_is_kept_as_data() -> None:
    """An empty reasoning value is preserved by the stream parser for later replay."""
    frame = (
        "event:queue_status\n"
        'data:{"choices":[{"index":0,"delta":{"reasoning_content":""},"finish_reason":null}],'
        '"position":2,"queueSize":5}'
    )

    updates, statuses = await _run(_sse(frame, CHUNK % "hi", "data: [DONE]"))

    assert statuses == []
    assert _text(updates) == "hi"
    assert any(
        content.type == "text_reasoning" and content.text == "" for update in updates for content in update.contents
    )


async def test_reasoning_on_delta_keeps_frame_as_data_chunk() -> None:
    """Non-empty reasoning is output, even when queue fields are also present."""
    frame = (
        'data:{"choices":[{"index":0,"delta":{"reasoning_content":"thinking"},"finish_reason":null}],'
        '"position":2,"queueSize":5}'
    )

    updates, statuses = await _run(_sse(frame, CHUNK % "hi", "data: [DONE]"))

    assert statuses == []
    assert _text(updates) == "hi"


async def test_queue_transition_logs_reach_user_log(caplog: pytest.LogCaptureFixture) -> None:
    """Position changes, release and refusal are readable in the main log volume."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="aixcoding.llm_queue")

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(2, 4)
        yield _queue_chunk(1, 3)
        yield _release_chunk()
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]

    messages = [record.getMessage() for record in caplog.records if record.name == "aixcoding.llm_queue"]
    assert sum("模型请求量大" in message for message in messages) == 2
    assert any("模型排队已放行" in message for message in messages)


async def test_queue_refusal_reaches_user_log(caplog: pytest.LogCaptureFixture) -> None:
    """A queue timeout leaves its gateway message in the user's main log."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="aixcoding.llm_queue")

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT", "queue wait expired"))):
            pass

    assert any(
        record.name == "aixcoding.llm_queue" and "queue wait expired" in record.getMessage()
        for record in caplog.records
    )


async def test_queue_heartbeats_stay_at_info_in_detail_log(
    detail_records: list[logging.LogRecord],
) -> None:
    """Each repeated position remains available when reconstructing the detailed wait log."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(2, 5)
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]

    heartbeats = [record for record in detail_records if "网关排队心跳" in record.getMessage()]
    assert len(heartbeats) == 1
    assert heartbeats[0].levelno == logging.INFO
