# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Startup orchestration for the internal update flow (design §3.5, revisions 21/32).

One asyncio task started next to the upstream update check once the main
screen is pushed.  Order: the gate (settings/CI/serve/pytest/source — the
same exemptions the upstream check grants), a FRESH check on every start
(the 24h interval gate is retired — owner decision, revision 21), the one
display decision (a candidate equal to the running version, or one the user
already skipped, shows nothing — revisions 9/32), the confirm dialog, and
on "update now" the single install path: download the manifest's
``artifact.url`` native installer directly to ``<config_dir>/updates/<version>/``
(reused when the same version is already on disk and verifies), then the
confirm-only ready dialog, then the detached wrapper.  Everything is fail-safe: any
problem ends the task silently and the TUI starts exactly as it would
without it.  A failed install no longer gates anything (revision 32: the D2
failure tally and the skip-today marker are retired); download failures
notify and stop, and the next start simply checks again.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import shutil
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import httpx

from chrys import __version__
from chrys.app.install_flavor import InstallFlavor, detect_install_flavor
from chrys.app.tui.terminal.title import running_under_textual_web_driver
from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.update import (
    AppUpdate,
    CheckOutcome,
    CheckResult,
    check_for_update,
    read_state,
    write_state,
)
from chrys.service.aixcoding.update.state import mark_skipped

from .dialog import CONFIRM, SKIP, UpdateConfirmDialog, UpdateReadyDialog
from .runner import start_update_and_exit

if TYPE_CHECKING:
    from collections.abc import Callable

    from chrys.app.tui.app import ChrysApp
    from chrys.app.tui.screens.main.screen import MainScreen

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree (ADR-0017, DEVELOPMENT.md §9) -- user decisions (confirm /
# skip) are user-facing INFO on the main channel, technical trace is detail.
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

#: Startup-modal wait budgets (revision 13): how long phase 1 waits for the
#: agent-load dialog to appear, and how long phase 2 waits for every modal
#: to clear.  Constants (not magic literals) so tests can shrink them.
STARTUP_MODAL_GRACE_SECONDS = 5.0
STARTUP_MODAL_TIMEOUT_SECONDS = 600.0
_POLL_SECONDS = 0.25

#: Download client budgets: connect fast, but give each body chunk room —
#: the package is tens of MB over an intranet link.  There is no total
#: ceiling: a stalled download leaves the flow waiting (no dialog, the TUI
#: keeps working) on a daemon thread that is simply abandoned at exit.
_DOWNLOAD_CONNECT_TIMEOUT = 15.0
_DOWNLOAD_READ_TIMEOUT = 60.0

_LAUNCH_FAILED_NOTICE = "自动更新未能启动，请稍后重试或手动更新。"

#: The backend serves the platform's native installer directly (no outer zip
#: archive): the client downloads, validates and launches it as-is.  Each OS
#: accepts only its own installer types (design revision 37, peer review B2):
#: a Windows client must never download, cache or reuse a Linux ``.deb`` even
#: when the manifest omits ``artifact.platform``.  Legacy archives (``.zip`` /
#: ``.tar.gz``) and the old portable ``aixcoding-cli.exe`` are never accepted.
#: NOTE (peer review N4): the shared platform model maps every non-Windows /
#: non-macOS OS to ``linux``; the unknown-platform gate is the request side's
#: ``service/aixcoding/update/client.py::_PLATFORMS`` check (``sys.platform``),
#: and ``runner.py`` keeps ``sys.platform`` for its host launcher branch.  The
#: empty-set branch below stays as a defensive fail-closed guard if platform
#: detection fails or the model key changes.
_PLATFORM_INSTALLER_SUFFIXES: dict[str, frozenset[str]] = {
    "windows": frozenset({".exe", ".msi"}),
    "macos": frozenset({".pkg"}),
    "linux": frozenset({".deb", ".rpm"}),
}
#: Container magic per installer suffix (HTML error pages and legacy archives
#: must fail the structural check before reaching the OS launcher).
_INSTALLER_MAGICS = {
    ".exe": b"MZ",
    ".msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
    ".pkg": b"xar!",
    ".deb": b"!<arch>\n",
    ".rpm": b"\xed\xab\xee\xdb",
}
_MIN_PACKAGE_BYTES = 1024
#: Fallback installer suffix per OS when a download URL has no usable basename.
_PLATFORM_DEFAULT_SUFFIXES = {"windows": ".exe", "macos": ".pkg", "linux": ".deb"}
#: The pre-34 portable entry, never an installer.
_LEGACY_INSTALLER_NAME = "aixcoding-cli.exe"
#: The retired zip-wrapping flow's unpack directory, cleaned up when a stale
#: cache is rejected.
_LEGACY_UNPACKED_DIR_NAME = "unpacked"
#: Windows reserved device names (extension included): ``aux.exe`` opens the
#: DOS device rather than a file, so such a member (or URL basename) is refused
#: instead of being written (peer review F5).
_WINDOWS_DEVICE_NAMES = frozenset(
    {"con", "prn", "aux", "nul"} | {f"com{index}" for index in range(1, 10)} | {f"lpt{index}" for index in range(1, 10)}
)
_DOWNLOAD_START_NOTICE = "正在下载新版本 v{version}…"
_DOWNLOAD_FAILED_NOTICE = "新版本下载失败，本次不更新，将在下次启动时重试。"
_NO_PACKAGE_NOTICE = "暂时无法获取更新包，本次不更新，将在下次启动时重试。"

UPDATES_DIR_NAME = "updates"
_PACKAGE_META_NAME = "package.json"


def start_internal_update_flow(app: ChrysApp, screen: MainScreen) -> asyncio.Task[None]:
    """Wire the flow as one background task; the task itself never raises."""
    return asyncio.create_task(_run_flow(app, screen))


def _running_in_ci() -> bool:
    return os.environ.get("CI", "").strip().lower() not in {"", "0", "false", "no"}


def _running_under_pytest() -> bool:
    """True under pytest — the wiring must not fire real requests from the upstream TUI tests.

    A function of its own (not an inline env read) so tests can turn the guard
    off and drive the flow's logic: pytest re-sets ``PYTEST_CURRENT_TEST``
    between the fixture and the call phase, so a fixture-time ``delenv`` is
    undone before the test body runs.
    """
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def _forced_for_local_smoke() -> bool:
    """Manual-smoke escape hatch: run the flow from a dev checkout anyway.

    ``AIXCODING_UPDATE_FORCE=1`` overrides only the SOURCE-flavour gate (the
    other exemptions — settings off, CI, serve, pytest — still hold), so the
    dialog chain can be driven by hand against the update mock from a repo
    checkout (design §3.5, revision 7).
    """
    return os.environ.get("AIXCODING_UPDATE_FORCE", "").strip().lower() not in {"", "0", "false", "no"}


def _gated(app: ChrysApp) -> bool:
    """The exemptions the upstream check grants, plus the pytest guard (design §3.5)."""
    if _running_under_pytest():
        # The C140 guard install uses the same marker to stay offline in tests.
        return True
    if _running_in_ci():
        return True
    if running_under_textual_web_driver():
        return True
    if detect_install_flavor() is InstallFlavor.SOURCE and not _forced_for_local_smoke():
        return True
    try:
        return not app.settings_handle.settings.update_check
    except Exception:
        # A settings read that cannot happen means the flow cannot be trusted
        # to respect its switch — stay quiet rather than guess.
        return True


def _notify(app: ChrysApp, message: str) -> None:
    with contextlib.suppress(Exception):
        app.notify(message, timeout=10)


def _should_ask(state) -> bool:
    """The one display rule, shared by a fresh answer and the cached fallback.

    "Remind next time" answers every start again: while a newer candidate
    exists and was not skipped, the dialog shows on each launch — the old
    once-per-calendar-day suppression is gone (owner decision, 2026-11-11).
    A candidate equal to the running version (a stale or dirty server answer)
    is not a candidate either, so it never reaches the dialog.

    ``force_upgrade`` outranks the user's skip (owner correction, 2026-12-07):
    a version the server now marks mandatory is offered even when it was
    skipped while still optional — otherwise exactly the users who must move
    would never see it again.  The forced dialog has no skip, so the earlier
    skip cannot re-arm itself.
    """
    if not state.latest or state.latest == __version__:
        return False
    if state.force_upgrade:
        return True
    return state.latest != state.skipped_version


async def _wait_for_startup_window(app: ChrysApp) -> None:
    """Hold the dialog until the startup modal window has passed (revision 13).

    The agent-load dialog (engine/tools build progress) is pushed right
    after the main screen — possibly *after* this flow starts — and eats
    every key while it is top, which reads as "Tab does not switch" on the
    update dialog.  Phase 1 waits briefly for it to appear (a fast build
    may never show one); phase 2 waits until no modal is on the stack at
    all.  Bounded both ways: a stuck build means no update dialog, never a
    broken one.
    """
    from chrys.app.tui.screens.dialogs.agent_load import AgentLoadDialog

    def _has_startup_modal() -> bool:
        with contextlib.suppress(Exception):
            return any(isinstance(screen, AgentLoadDialog) for screen in app.screen_stack)
        return False

    def _stack_clean() -> bool:
        with contextlib.suppress(Exception):
            return not any(screen.is_modal for screen in app.screen_stack)
        return False

    for _ in range(round(STARTUP_MODAL_GRACE_SECONDS / _POLL_SECONDS)):
        if _has_startup_modal():
            break
        await asyncio.sleep(_POLL_SECONDS)
    for _ in range(round(STARTUP_MODAL_TIMEOUT_SECONDS / _POLL_SECONDS)):
        if _stack_clean():
            return
        await asyncio.sleep(_POLL_SECONDS)


def _deliver_factory(loop: asyncio.AbstractEventLoop) -> tuple[Callable[[str], None], asyncio.Future[str]]:
    """A one-shot dialog answer deliverer bound to ``loop`` (flow's dialog plumbing)."""
    answered: asyncio.Future[str] = loop.create_future()

    def deliver(answer: str) -> None:
        if not answered.done():
            answered.set_result(answer)

    return deliver, answered


async def _ask_confirm(app: ChrysApp, update: AppUpdate) -> str | None:
    """The 3-button confirm dialog, shown when the update warrants it.

    ``None`` when the version is not a real candidate (current or empty);
    the startup-modal wait runs inside so tests stubbing this helper skip
    the TUI entirely.
    """
    if not update.version or update.version == __version__:
        return None
    await _wait_for_startup_window(app)
    deliver, answered = _deliver_factory(asyncio.get_running_loop())
    app.push_screen(UpdateConfirmDialog(update, deliver))
    return await answered


async def _ask_ready(app: ChrysApp, update: AppUpdate) -> str | None:
    """The package-is-ready dialog: confirm only (design revision 21)."""
    await _wait_for_startup_window(app)
    deliver, answered = _deliver_factory(asyncio.get_running_loop())
    app.push_screen(UpdateReadyDialog(update, deliver))
    return await answered


async def _run_flow(app: ChrysApp, screen: MainScreen) -> None:
    try:
        await _flow(app, screen)
    except asyncio.CancelledError:
        raise
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "自动更新流程失败。", exc_info=True)


async def _flow(app: ChrysApp, screen: MainScreen) -> None:
    if _gated(app):
        return
    config_dir = get_platform().config_dir

    # A fresh check on EVERY start (revision 21: the 24h interval gate is
    # retired) and no failure gate at all (revision 32: a failed install no
    # longer stops the next start from asking the server again).
    state = read_state(config_dir)
    result = await _fetch_in_background()
    if result.outcome is CheckOutcome.CANDIDATE and result.update is not None:
        state = replace(
            state,
            checked_at=time.time(),
            latest=result.update.version,
            force_upgrade=result.update.force_upgrade,
        )
        write_state(config_dir, state)
    elif result.outcome is CheckOutcome.NO_UPDATE:
        # 204/304 is a verdict, not a failure: the server has nothing for this
        # machine, so a cached candidate (and its force flag) is stale and must
        # not resurface (design revision 35, peer review B1).  ``skipped_version``
        # is version-scoped and stays: it records what the user refused, which
        # the server cannot contradict.
        state = replace(state, checked_at=time.time(), latest="", force_upgrade=False)
        write_state(config_dir, state)
    elif result.outcome is CheckOutcome.SKIPPED:
        # The query could not be built, so there is no verdict either way; the
        # cache may not drive a dialog on such a machine.
        _detail_log.log(_DETAIL_LEVEL, "本次未检查（查询参数不可构造），不弹更新提示。")
        return
    # FAILED keeps the cached verdict: the offline fallback below is exactly
    # the case it exists for (N1 notifies when that stale candidate has no URL).

    # One display decision for both paths (revisions 9/32): the answer -- fresh
    # or cached -- is compared against the running version and the version the
    # user skipped; only a real, un-skipped candidate reaches the dialog.
    if not _should_ask(state):
        _detail_log.log(
            _DETAIL_LEVEL,
            "无候选版本需提醒（最新 %r，当前 %r，已跳过 %r）。",
            state.latest,
            __version__,
            state.skipped_version,
        )
        return
    update = (
        result.update
        if result.update is not None
        else AppUpdate(version=state.latest, download_url="", force_upgrade=state.force_upgrade)
    )
    _log.info("发现新版本 %s（当前 %s），等待确认。", update.version, __version__)
    _detail_log.log(_DETAIL_LEVEL, "候选版本 %r（force_upgrade=%s），弹确认框。", update.version, update.force_upgrade)

    answer = await _ask_confirm(app, update)
    if answer != CONFIRM:
        # LATER needs no record: the dialog shows again on the next start
        # (revision 9).  SKIP persists the version.
        if answer == SKIP:
            state = mark_skipped(config_dir, state, update.version, now=time.time())
            _log.info("已跳过版本 %s，不再提醒。", update.version)
            _detail_log.log(_DETAIL_LEVEL, "已跳过版本 %s，不再提醒。", update.version)
        return

    package_path = await _confirm_update(app, config_dir, update)
    if package_path is None:
        return

    suffix = f"（新版本 {update.version}）"
    _log.info("已确认自动更新%s，程序即将退出并安装新版本。", suffix)
    _detail_log.log(_DETAIL_LEVEL, "已确认自动更新%s，程序即将退出并安装新版本。", suffix)
    _start_update(app, config_dir, package_path, update.version)


async def _confirm_update(app: ChrysApp, config_dir, update: AppUpdate) -> Path | None:
    """Get the installer on disk, then show the ready dialog; None stops the flow.

    The single install path (design revision 21, direct installer): a
    same-version installer already downloaded and verified (including its
    recorded byte length, revision 37) is reused; otherwise the manifest URL
    is downloaded and verified now.  Download failures notify and stop — no
    dialog, and the next start simply retries (revision 32 retired the failure
    tally that used to count them).  There is no content-digest step: the
    frozen contract's ``artifact`` carries none (design revision 24).
    """
    # Off the event loop: the reuse check reads and validates the installer
    # (tens of MB) and drops a rejected cache tree, so it would stall the TUI
    # for as long as those disk reads take (peer review F7).
    installer_path = await asyncio.to_thread(_find_ready_package, config_dir, update)
    if installer_path is None:
        if not update.download_url:
            # The cached-verdict fallback carries no URL (the fresh check had
            # failed, usually offline): say so instead of ending silently
            # (peer review N1) — the user just clicked 立即更新.
            _notify(app, _NO_PACKAGE_NOTICE)
            _detail_log.log(_DETAIL_LEVEL, "无下载地址且无可用本地包，跳过更新。")
            return None
        _notify(app, _DOWNLOAD_START_NOTICE.format(version=update.version))
        installer_path = await _download_in_background(config_dir, update)
        if installer_path is None:
            _notify(app, _DOWNLOAD_FAILED_NOTICE)
            return None
        _write_package_meta(config_dir, update, installer_path)
    answer = await _ask_ready(app, update)
    return installer_path if answer == CONFIRM else None


def _updates_root(config_dir) -> Path:
    return Path(config_dir) / UPDATES_DIR_NAME


def _package_dir(config_dir, version: str) -> Path:
    return _updates_root(config_dir) / version


def _platform_os_name() -> str:
    """This machine's OS name from the shared platform model, or '' when unknown."""
    try:
        return get_platform().os_name
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "平台信息读取失败。", exc_info=True)
        return ""


def _allowed_installer_suffixes() -> frozenset[str]:
    """The installer suffixes THIS platform accepts (fail closed on unknown/failed detection).

    ``detect_platform()`` maps every non-Windows/macOS OS to ``linux``; the real
    unknown-platform gate is ``client._PLATFORMS`` (peer review N4).  An empty
    set here is a defensive guard only (platform detection raised or the key
    changed), never a reachable normal path.
    """
    return _PLATFORM_INSTALLER_SUFFIXES.get(_platform_os_name(), frozenset())


def _default_package_name() -> str:
    """Fallback file name for a nameless URL, carrying this platform's installer suffix."""
    suffix = _PLATFORM_DEFAULT_SUFFIXES.get(_platform_os_name(), "")
    return f"aixcoding-update-package{suffix}"


def _safe_url_basename(url: str) -> str:
    """The URL's file name, sanitized; a nameless URL degrades to a fixed installer name.

    ``package.json`` is reserved out of the way too (peer review N2): it is
    this directory's metadata file, and a package written under that name
    would be overwritten by ``_write_package_meta`` and then handed to the
    launcher as JSON.  The fallback keeps an installer suffix so a nameless
    URL still produces a file ``_package_problem`` can accept.  A basename
    WITH a name but no installer suffix (e.g. ``/download``) is left as-is and
    rejected by ``_package_problem`` — the client never guesses an extension.
    """
    name = Path(urlsplit(url).path).name.strip()
    if (
        not name
        or name in {".", "..", _PACKAGE_META_NAME}
        or "/" in name
        or "\\" in name
        or _is_windows_device_name(name)
    ):
        return _default_package_name()
    return name


def _find_ready_package(config_dir, update: AppUpdate) -> Path | None:
    """The downloaded installer for THIS version that is still usable; None otherwise.

    Reuse requires the metadata written after the last successful download
    (same version) and the installer itself — re-validated on EVERY start: a
    truncated download or a legacy zip cache would otherwise be handed to the
    OS installer.  A cache that fails any check is deleted, metadata and legacy
    unpacked tree included, so the caller downloads cleanly again.
    """
    directory = _package_dir(config_dir, update.version)
    meta_path = directory / _PACKAGE_META_NAME
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(meta, dict) or meta.get("version") != update.version:
        return None
    name = meta.get("package")
    if not isinstance(name, str) or not _is_plain_file_name(name):
        return None
    package_path = directory / name
    problem = _cache_problem(package_path, meta)
    if problem is not None:
        _detail_log.log(_DETAIL_LEVEL, "缓存的更新包校验失败：%s（%s）", problem, package_path)
        _drop_cached_package(directory, name)
        return None
    return package_path


def _cache_problem(path: Path, meta: dict[str, object]) -> str | None:
    """Why a cached installer cannot be reused, or None (design revision 37, B1/B2).

    Reuse requires the ``size`` recorded when the download completed to match
    the file on disk now — a cache truncated after it was stamped is caught
    here even when its prefix still passes the structural check and is over
    the 1 KiB floor.  Metadata without a valid recorded size (e.g. revision
    36) cannot prove completeness, so it is rejected and re-downloaded too.
    """
    recorded = meta.get("size")
    if isinstance(recorded, bool) or not isinstance(recorded, int) or recorded <= 0:
        return "元数据缺少有效的文件长度记录"
    problem = _package_problem(path)
    if problem is not None:
        return problem
    try:
        actual = path.stat().st_size
    except OSError as exc:
        return f"无法读取：{exc}"
    if actual != recorded:
        return f"文件大小 {actual} 与登记长度 {recorded} 不符"
    return None


def _is_plain_file_name(value: object) -> bool:
    """A bare file name with no directory part (metadata may not point out of its dir)."""
    return (
        isinstance(value, str) and bool(value) and value not in {".", ".."} and "/" not in value and "\\" not in value
    )


def _drop_cached_package(directory: Path, package_name: str) -> None:
    """Best-effort removal of a cache this client will not reuse.

    The installer, its metadata and any legacy unpacked tree go together: a
    partial removal would let the next start trust a half-deleted cache again.
    """
    for victim in (directory / package_name, directory / _PACKAGE_META_NAME):
        _unlink_quietly(victim)
    shutil.rmtree(directory / _LEGACY_UNPACKED_DIR_NAME, ignore_errors=True)


def _unlink_quietly(path: Path | None) -> None:
    if path is None:
        return
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


def _write_package_meta(config_dir, update: AppUpdate, installer_path: Path) -> None:
    """Stamp the download as complete (the reuse marker for the next start).

    ``package`` names the installer on disk (the same sanitized basename the
    download used) and ``size`` records its byte length now, so a later start
    can tell a truncated cache from the completed download (design revision
    37, peer review B1).  An unreadable installer writes no marker: without
    a recorded length the cache could never pass reuse.
    """
    try:
        size = installer_path.stat().st_size
    except OSError:
        _detail_log.log(_DETAIL_LEVEL, "无法读取更新包大小，不写入复用元数据。", exc_info=True)
        return
    if size <= 0:
        _detail_log.log(_DETAIL_LEVEL, "更新包长度为 0，不写入复用元数据。")
        return
    payload = json.dumps(
        {
            "version": update.version,
            "package": installer_path.name,
            "size": size,
            "url": update.download_url,
            "downloaded_at": time.time(),
        },
        ensure_ascii=False,
    )
    try:
        _package_dir(config_dir, update.version).mkdir(parents=True, exist_ok=True)
        (_package_dir(config_dir, update.version) / _PACKAGE_META_NAME).write_text(payload + "\n", encoding="utf-8")
    except OSError:
        _detail_log.log(_DETAIL_LEVEL, "无法写入更新包元数据。", exc_info=True)


def _package_problem(path: Path) -> str | None:
    """Why the downloaded file is not this platform's native installer, or None.

    Structural checks only: the suffix is one of THIS platform's installer
    types (design revision 37, peer review B2 — a Linux ``.deb`` is refused on
    Windows even when the manifest omits ``artifact.platform``; a legacy
    ``.zip``/``.tar.gz`` archive or the old portable ``aixcoding-cli.exe`` is
    refused too), the file is big enough and starts with that installer
    container's magic.  Authenticity stays the platform's job (Authenticode /
    Developer ID / dpkg signature), never a home-grown digest.
    """
    suffix = path.suffix.lower()
    allowed_suffixes = _allowed_installer_suffixes()
    if suffix not in allowed_suffixes:
        allowed = "/".join(sorted(allowed_suffixes)) or "无"
        return f"扩展名不是本平台安装程序（收到 {suffix or '无扩展名'}，本平台允许 {allowed}）"
    if path.name.lower() == _LEGACY_INSTALLER_NAME:
        return f"{_LEGACY_INSTALLER_NAME} 是旧版 CLI 可执行文件，不是安装程序"
    magic = _INSTALLER_MAGICS[suffix]
    try:
        size = path.stat().st_size
        if size < _MIN_PACKAGE_BYTES:
            return f"文件过小（{size} 字节，至少 {_MIN_PACKAGE_BYTES}）"
        with path.open("rb") as stream:
            prefix = stream.read(len(magic))
    except OSError as exc:
        return f"无法读取：{exc}"
    if prefix != magic:
        return f"文件头 {prefix!r} 不是有效的 {suffix} 安装程序（期望 {magic!r}）"
    return None


def _is_windows_device_name(name: str) -> bool:
    """True for a reserved DOS device name (``con``, ``nul``, ``com1``, ... (F5))."""
    stem = name.split(".", 1)[0].rstrip(" ").lower()
    return stem in _WINDOWS_DEVICE_NAMES


def _download_package(url: str, directory: Path) -> Path | None:
    """Download the release installer and return it, or None when it fails validation.

    Runs on a daemon thread (upstream's ``_fetch_in_background`` pattern —
    a hanging connection cannot be cancelled, so the thread is simply left
    behind at exit).  The body lands in a PRIVATE per-download ``.part``
    sibling (``tempfile.mkstemp``) and is renamed only on completion, so a
    killed download never leaves a usable package and concurrent instances
    never share or rename each other's temporary file; a failing task removes
    only its own ``.part`` and never an existing published target (peer review
    B4).  A completed file must pass ``_package_problem`` (this platform's installer
    suffix, size, container magic), otherwise nothing is handed on.  A partial
    response (HTTP 206 / ``Content-Range``, peer review B1) or a body shorter
    than its declared ``Content-Length`` is refused and its temporary file
    removed as well.  The request asks for ``Accept-Encoding: identity``
    (peer review N1): the installer is already compressed and gains nothing
    from transport gzip.  A gateway may still compress the response anyway, so
    the declared length is compared with ``response.num_bytes_downloaded`` —
    the RAW transfer byte count — while the decoded bytes are what land in the
    file and what ``package.json`` records as ``size`` (design revision 39,
    peer review B3).  Comparing ``iter_bytes()`` (decoded) with the encoded
    ``Content-Length`` would reject every gzipped response.  The transport
    length check catches truncation and cache corruption only — a same-origin
    plaintext server can always truncate and self-report the shorter length;
    authenticity stays the platform's job.  ``trust_env=False`` like every
    aixcoding client: the intranet endpoint is reached directly, untouched by
    local proxy variables.
    """
    name = _safe_url_basename(url)
    target = directory / name
    partial: Path | None = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        partial = _create_partial(directory, name)
        timeout = httpx.Timeout(
            _DOWNLOAD_CONNECT_TIMEOUT,
            read=_DOWNLOAD_READ_TIMEOUT,
            write=_DOWNLOAD_READ_TIMEOUT,
            pool=_DOWNLOAD_CONNECT_TIMEOUT,
        )
        with (
            httpx.Client(timeout=timeout, trust_env=False, follow_redirects=True) as client,
            client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response,
        ):
            response.raise_for_status()
            if response.status_code != 200 or response.headers.get("Content-Range"):
                _detail_log.log(
                    _DETAIL_LEVEL,
                    "新版本下载返回部分响应（HTTP %s），拒绝安装包（url=%s）",
                    response.status_code,
                    url,
                )
                _unlink_quietly(partial)
                return None
            raw_length = response.headers.get("Content-Length")
            declared_length: int | None = None
            if raw_length is not None:
                stripped = raw_length.strip()
                if not stripped.isdigit():
                    _detail_log.log(_DETAIL_LEVEL, "新版本下载响应长度头无效：%r（url=%s）", raw_length, url)
                    _unlink_quietly(partial)
                    return None
                declared_length = int(stripped)
            written = 0
            with partial.open("wb") as sink:
                for chunk in response.iter_bytes():
                    sink.write(chunk)
                    written += len(chunk)
            # Compare the declared length with the RAW transfer bytes, not with
            # the decoded ``written`` count: a gzip-encoded response decodes to
            # more bytes than its Content-Length (peer review B3).
            transferred = response.num_bytes_downloaded
            if declared_length is not None and transferred != declared_length:
                _detail_log.log(
                    _DETAIL_LEVEL,
                    "新版本下载传输长度不符（实收 %s 字节，声明 %s 字节，落盘解码 %s 字节），丢弃安装包（url=%s）",
                    transferred,
                    declared_length,
                    written,
                    url,
                )
                _unlink_quietly(partial)
                return None
        _replace_partial(partial, target)
        problem = _package_problem(target)
        if problem is not None:
            _detail_log.log(_DETAIL_LEVEL, "新版本安装包校验失败：%s（url=%s）", problem, url)
            _unlink_quietly(target)
            _unlink_quietly(partial)
            return None
        return target
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "新版本下载失败：%s", url, exc_info=True)
        _unlink_quietly(partial)
        return None


def _create_partial(directory: Path, name: str) -> Path:
    """Reserve a download-private temporary sibling in the target directory.

    Every download gets its own ``.part`` file (peer review B4): concurrent
    instances fetching the same version/name must never share, overwrite or
    rename each other's temporary file, and a failing task only removes its own.
    """
    fd, partial_name = tempfile.mkstemp(prefix=f"{name}.", suffix=".part", dir=directory)
    os.close(fd)
    return Path(partial_name)


def _replace_partial(partial: Path, target: Path) -> None:
    """Move a finished per-download ``.part`` onto ``target``.

    Only a verified same-name directory blocking the destination is cleared and
    the rename retried (peer review N5).  A same-name directory blocker includes
    the legacy ``unpacked/`` residue directory when a URL basename happens to be
    ``unpacked`` (``_drop_cached_package`` already removes that residue
    unconditionally, so clearing it is harmless).  Every other failure —
    including the source ``.part`` already vanishing (another instance completed
    first) or a locked/unwritable target — propagates without touching the
    existing ``target``: another instance may have just published a valid
    installer there (peer review B4).  The caller cleans up only its own
    ``.part``.
    """
    try:
        partial.replace(target)
    except OSError:
        if not partial.exists():
            raise
        if not (target.is_dir() and not target.is_symlink()):
            raise
        shutil.rmtree(target, ignore_errors=True)
        partial.replace(target)


async def _download_in_background(config_dir, update: AppUpdate) -> Path | None:
    """``_download_package`` on a daemon thread of its own — download and validate the installer.

    The result is the INSTALLER itself, already validated for the OS launcher.
    """
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[Path | None] = loop.create_future()

    def deliver(result: Path | None) -> None:
        if not answer.done():
            answer.set_result(result)

    def work() -> None:
        result = _download_package(update.download_url, _package_dir(config_dir, update.version))
        with contextlib.suppress(RuntimeError):  # the loop closed while the download ran
            loop.call_soon_threadsafe(deliver, result)

    threading.Thread(target=work, name="aixcoding-update-download", daemon=True).start()
    return await answer


def _start_update(
    app: ChrysApp,
    config_dir,
    package_path: Path,
    version: str,
) -> None:
    if not start_update_and_exit(
        config_dir,
        app.exit,
        package_path=package_path,
        version=version,
    ):
        _notify(app, _LAUNCH_FAILED_NOTICE)


async def _fetch_in_background() -> CheckResult:
    """``check_for_update`` on a daemon thread of its own (upstream's pattern).

    A hanging name lookup cannot be cancelled; on the event loop's worker
    threads it would hold up the app's exit until it gave up — a daemon
    thread is simply left behind.  The outcome (candidate / no update / failed
    / skipped) crosses the thread boundary intact: the flow's cache decision
    depends on it (design revision 35).
    """
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[CheckResult] = loop.create_future()

    def deliver(result: CheckResult) -> None:
        if not answer.done():
            answer.set_result(result)

    def work() -> None:
        try:
            result = asyncio.run(check_for_update())
        except Exception:
            # The rare asyncio.run-level failure: every network/status/parse
            # failure was already logged inside check_for_update's branches.
            _detail_log.log(_DETAIL_LEVEL, "更新检查任务异常。", exc_info=True)
            result = CheckResult(CheckOutcome.FAILED)
        with contextlib.suppress(RuntimeError):  # the loop closed while the check ran
            loop.call_soon_threadsafe(deliver, result)

    threading.Thread(target=work, name="aixcoding-update-check", daemon=True).start()
    return await answer
