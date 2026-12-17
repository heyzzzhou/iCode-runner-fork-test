# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Fixtures shared by the llm_queue behavior anchors.

Carries a local ``wait_until`` equivalent (ADR-0001 keeps this tree from
sharing a failure domain with ``tests/support``).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

DETAIL_LEVEL = 5
"""Mirrors ``DETAIL_LEVEL`` in ``kernel/aixcoding/diagnostics/logging_support``."""


async def wait_until(
    predicate: Callable[[], object],
    *,
    timeout: float = 10.0,
    interval: float = 0.02,
    pilot: Any | None = None,
) -> bool:
    """Return whether *predicate* became truthy before the deadline.

    With a ``pilot`` the loop pumps the Textual event loop (``pause()``);
    without one it sleeps, so plain-asyncio callers work too. Polling avoids
    scheduler races seen on loaded Windows CI workers, where a single
    ``asyncio.sleep(0)`` may return before a fire-and-forget task runs.
    """
    deadline = time.monotonic() + timeout
    while True:
        if predicate():
            return True
        if pilot is not None:
            await pilot.pause()
        else:
            await asyncio.sleep(interval)
        if time.monotonic() >= deadline:
            return False


@pytest.fixture
def detail_records() -> Iterator[list[logging.LogRecord]]:
    """Capture the file-only ``aixcoding.detail`` subtree, which ``caplog`` cannot see.

    The subtree is non-propagating in production (ADR-0017), so a test that wants
    its records must attach to it and save/restore its state like the diagnostics
    tests do.
    """
    detail = logging.getLogger("aixcoding.detail")
    saved = (detail.handlers[:], detail.propagate, detail.level)
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    capture = _Capture()
    capture.setLevel(logging.NOTSET)
    logging.addLevelName(DETAIL_LEVEL, "DETAIL")
    detail.setLevel(DETAIL_LEVEL)
    detail.propagate = False
    detail.addHandler(capture)
    yield records
    detail.handlers[:] = saved[0]
    detail.propagate, detail.level = saved[1], saved[2]
