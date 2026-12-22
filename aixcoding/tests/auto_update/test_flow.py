# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Flow tests: the gate matrix, the display decision, and the state transitions.

The dialogs and the network fetch are stubbed — their contracts are pinned
by ``test_dialog.py`` and ``test_client.py``; here the sequencing is the
object under test (design §3.5, revisions 21/32: a fresh check on every
start with no failure gate, one display decision for fresh and cached
answers, then the confirm dialog, then the single install path — download or
reuse the local package, the ready dialog, the wrapper).

Design: aixcoding/docs/batches/auto-update/design.md §3.5
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import json
import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from aixcoding.mock.update import server as update_server

from chrys import __version__ as CURRENT_VERSION
from chrys.app.aixcoding.update import flow as flow_module
from chrys.app.aixcoding.update.dialog import CONFIRM, LATER, SKIP, UpdateConfirmDialog
from chrys.service.aixcoding.update.client import AppUpdate, CheckOutcome, CheckResult
from chrys.service.aixcoding.update.state import UpdateState, read_state, write_state

NEW_VERSION = "999.0.0"
NEWER = NEW_VERSION if CURRENT_VERSION != NEW_VERSION else "999.0.1"


class _FakeApp:
    """The surface the flow touches on ChrysApp, recorded."""

    def __init__(self, *, update_check: bool = True, settings_error: bool = False) -> None:
        self._settings_error = settings_error
        self._settings = SimpleNamespace(update_check=update_check)
        self.notifications: list[str] = []
        self.exited: list[bool] = []

    @property
    def settings_handle(self) -> Any:
        if self._settings_error:
            raise RuntimeError("unreadable settings")
        return SimpleNamespace(settings=self._settings)

    def notify(self, message: str, **_kwargs: Any) -> None:
        self.notifications.append(message)

    def exit(self, *_args: Any, **_kwargs: Any) -> None:
        self.exited.append(True)


class _FakeScreen:
    """The flow only receives the screen; it never reads from it."""


def _pin_platform(
    monkeypatch: pytest.MonkeyPatch,
    os_name: str,
    *,
    config_dir: Path | None = None,
) -> None:
    """Pin the flow's platform model (``os_name`` + config dir) for this test."""
    monkeypatch.setattr(
        flow_module,
        "get_platform",
        lambda: SimpleNamespace(config_dir=config_dir or Path("/fake-config"), os_name=os_name),
    )


@pytest.fixture(autouse=True)
def _default_platform(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Default to Linux under a per-test temp dir; platform tests override ``_pin_platform``."""
    _pin_platform(monkeypatch, "linux", config_dir=tmp_path)


def _ungate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear every gate the flow checks, so the test drives the logic itself."""
    monkeypatch.setattr(flow_module, "_running_under_pytest", lambda: False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(flow_module, "running_under_textual_web_driver", lambda: False)
    monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.PIP)


def _package_dir(tmp_path: Path, version: str = NEW_VERSION) -> Path:
    return tmp_path / flow_module.UPDATES_DIR_NAME / version


def _make_installer(tmp_path: Path, *, name: str = "AIxCoding-999.0.0.deb", version: str = NEW_VERSION) -> Path:
    """The native installer a real direct download leaves behind."""
    directory = _package_dir(tmp_path, version)
    directory.mkdir(parents=True, exist_ok=True)
    installer = directory / name
    magic = flow_module._INSTALLER_MAGICS.get(installer.suffix.lower(), b"!<arch>\n")
    installer.write_bytes(magic + b"x" * 2048)
    return installer


#: The download URL every drilled check hands out (a direct native installer).
PACKAGE_URL = "http://m/AIxCoding-999.0.0.deb"


@pytest.fixture
def board(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    """An ungated flow over ``tmp_path``: answers scripted, network stubbed."""
    _ungate(monkeypatch)
    _pin_platform(monkeypatch, "linux", config_dir=tmp_path)

    state: dict[str, Any] = {
        "answers": [],  # what the confirm dialog will say, in order (None = not shown)
        "ready_answers": [],  # what the ready dialog will say, in order
        "shown": [],  # what the confirm dialog was asked about
        "ready_shown": [],  # what the ready dialog was asked about
        "found": [],  # what the network fetch will return, in order
        "downloads": [],  # what the download step will return, in order
        "downloaded": [],  # (url, version) the download step was asked for
        "updates": [],  # start_update_and_exit calls
    }

    async def _ask_confirm(app: Any, update: AppUpdate) -> str | None:
        state["shown"].append(update)
        if not state["answers"]:
            return None
        answer = state["answers"].pop(0)
        return None if answer is None else answer

    async def _ask_ready(app: Any, update: AppUpdate) -> str | None:
        state["ready_shown"].append(update)
        if not state["ready_answers"]:
            return None
        answer = state["ready_answers"].pop(0)
        return None if answer is None else answer

    async def _fetch() -> Any:
        """The stubbed check; a bare ``AppUpdate`` is shorthand for a candidate answer."""
        if not state["found"]:
            return CheckResult(CheckOutcome.FAILED)  # a failed check: the cache may stand in
        value = state["found"].pop(0)
        if isinstance(value, AppUpdate):
            return CheckResult(CheckOutcome.CANDIDATE, value)
        return value

    async def _download(config_dir: Any, update: AppUpdate) -> Path | None:
        state["downloaded"].append((update.download_url, update.version))
        if not state["downloads"]:
            return None
        return state["downloads"].pop(0)

    monkeypatch.setattr(flow_module, "_ask_confirm", _ask_confirm)
    monkeypatch.setattr(flow_module, "_ask_ready", _ask_ready)
    monkeypatch.setattr(flow_module, "_fetch_in_background", _fetch)
    monkeypatch.setattr(flow_module, "_download_in_background", _download)

    def _update(config_dir: Any, exit_app: Any, **kwargs: Any) -> bool:
        state["updates"].append((config_dir, kwargs))
        exit_app()
        return True

    monkeypatch.setattr(flow_module, "start_update_and_exit", _update)
    return SimpleNamespace(state=state, tmp_path=tmp_path, monkeypatch=monkeypatch)


async def test_gates_silence_the_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each exemption alone keeps the flow from even reading the state files."""
    for gate in ("pytest", "ci", "served", "source", "settings-off", "settings-error"):
        _ungate(monkeypatch)
        monkeypatch.setattr(flow_module, "read_state", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError()))
        app = _FakeApp()
        if gate == "pytest":
            monkeypatch.setattr(flow_module, "_running_under_pytest", lambda: True)
        elif gate == "ci":
            monkeypatch.setenv("CI", "true")
        elif gate == "served":
            monkeypatch.setattr(flow_module, "running_under_textual_web_driver", lambda: True)
        elif gate == "source":
            monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.SOURCE)
        elif gate == "settings-off":
            app = _FakeApp(update_check=False)
        else:
            app = _FakeApp(settings_error=True)

        await flow_module._flow(app, _FakeScreen())  # must not touch read_state


async def test_source_gate_yields_to_the_local_smoke_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """AIXCODING_UPDATE_FORCE=1 overrides only the SOURCE gate (design §3.5 rev 7)."""
    _ungate(monkeypatch)
    monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.SOURCE)

    monkeypatch.delenv("AIXCODING_UPDATE_FORCE", raising=False)
    assert flow_module._gated(_FakeApp()) is True, "a source checkout stays gated without the override"

    monkeypatch.setenv("AIXCODING_UPDATE_FORCE", "1")
    assert flow_module._gated(_FakeApp()) is False, "the override lets a source checkout run the flow"

    monkeypatch.setenv("CI", "true")
    assert flow_module._gated(_FakeApp()) is True, "no other gate is weakened by the override"


async def test_leftover_failure_files_no_longer_gate_the_flow(board: Any) -> None:
    """Revision 32: the D2 files are inert — an old install failure never skips the check."""
    (board.tmp_path / "update-failures").write_text("1\n2\n3\n", encoding="utf-8")
    (board.tmp_path / "update-skip-today").write_text("x\n", encoding="utf-8")
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [LATER]

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["found"] == [], "the fresh check still runs"
    assert board.state["shown"], "a leftover failure file never hides the dialog"
    assert app.notifications == [], "no skip notice any more — the failures are not read"


def test_safe_url_basename_reserves_the_metadata_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """N2: a URL named package.json must not collide with the reuse metadata."""
    _pin_platform(monkeypatch, "linux")
    fallback = "aixcoding-update-package.deb"
    assert flow_module._safe_url_basename("http://m/package.json") == fallback
    assert flow_module._safe_url_basename("http://m/AIxCoding-999.0.0.deb") == "AIxCoding-999.0.0.deb"
    assert flow_module._safe_url_basename("http://m/") == fallback
    assert flow_module._safe_url_basename("http://m/..") == fallback


def test_safe_url_basename_fallback_keeps_each_platform_installer_suffix(monkeypatch: pytest.MonkeyPatch) -> None:
    for os_name, suffix in (("windows", ".exe"), ("macos", ".pkg"), ("linux", ".deb")):
        _pin_platform(monkeypatch, os_name)
        assert flow_module._safe_url_basename("http://m/") == f"aixcoding-update-package{suffix}"


def test_safe_url_basename_refuses_a_device_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_platform(monkeypatch, "linux")
    fallback = "aixcoding-update-package.deb"
    assert flow_module._safe_url_basename("http://m/con.deb") == fallback
    assert flow_module._safe_url_basename("http://m/nul") == fallback
    assert flow_module._safe_url_basename("http://m/AIxCoding-999.0.0.deb") == "AIxCoding-999.0.0.deb"


def test_should_ask_rules() -> None:
    assert flow_module._should_ask(UpdateState(latest=NEWER)) is True
    assert flow_module._should_ask(UpdateState(latest=CURRENT_VERSION)) is False
    assert flow_module._should_ask(UpdateState(latest="")) is False
    assert flow_module._should_ask(UpdateState(latest=NEWER, skipped_version=NEWER)) is False
    # "Remind next time" suppresses nothing: the dialog shows on every start
    # while a newer candidate exists (design revision 9).
    assert flow_module._should_ask(UpdateState(latest=NEWER, force_upgrade=True)) is True
    # A forced answer outranks the earlier skip (owner correction 2026-12-07).
    assert flow_module._should_ask(UpdateState(latest=NEWER, skipped_version=NEWER, force_upgrade=True)) is True
    assert flow_module._should_ask(UpdateState(latest=CURRENT_VERSION, force_upgrade=True)) is False


async def test_fresh_check_happens_on_every_start(board: Any) -> None:
    """Revision 21: the 24h interval gate is retired — every start is a real check."""
    write_state(board.tmp_path, UpdateState(checked_at=time.time()))  # stamped seconds ago
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [LATER]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["found"] == [], "the check ran even though the cache was stamped this second"
    state = read_state(board.tmp_path)
    assert state.latest == NEWER, "the fetched candidate is cached for the offline fallback"
    assert state.checked_at > 0


async def test_failed_check_falls_back_to_the_cached_verdict(board: Any) -> None:
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["answers"] = [LATER]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"], "the cached verdict still shows when the fresh check fails"


async def test_no_candidate_when_the_check_fails_and_the_cache_is_empty(board: Any) -> None:
    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [] and board.state["ready_shown"] == []


async def test_no_update_answer_clears_a_cached_candidate(board: Any) -> None:
    """B1 drill: 999.0.0 cached + a fresh 204 must show nothing.

    The old code treated 204 as "check failed", kept ``latest`` and offered the
    stale candidate on every start; confirming then only produced the "no
    package" notice.  204 is a verdict, so the cache is retired.
    """
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["shown"] == [], "a 204 answer never re-offers the cached candidate"
    assert app.notifications == [], "and nothing is announced either"
    state = read_state(board.tmp_path)
    assert state.latest == "" and state.force_upgrade is False, "the stale verdict is cleared on disk"
    assert state.checked_at > 0, "the check itself is still stamped"


async def test_no_update_answer_clears_a_withdrawn_forced_candidate(board: Any) -> None:
    """A forced release the server stops advertising must stop nagging (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER, force_upgrade=True))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "the forced dialog does not come back for a withdrawn release"
    assert read_state(board.tmp_path).force_upgrade is False


async def test_skipped_check_neither_offers_nor_clears_the_cache(board: Any) -> None:
    """Out-of-contract params are no verdict: nothing is offered and the cache stays (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=1.0, latest=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.SKIPPED)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "no check ran, so nothing is offered"
    assert read_state(board.tmp_path) == UpdateState(checked_at=1.0, latest=NEWER), "the cache is untouched"


async def test_no_update_answer_leaves_the_user_skip_record(board: Any) -> None:
    """``skipped_version`` is version-scoped and survives a 204 (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=1.0, latest=NEWER, skipped_version=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert read_state(board.tmp_path).skipped_version == NEWER


async def test_confirm_downloads_then_ready_dialog_then_starts(board: Any) -> None:
    """The single install path: download → ready dialog → launcher."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    installer_path = _make_installer(board.tmp_path)
    board.state["downloads"] = [installer_path]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [(PACKAGE_URL, NEWER)]
    assert len(board.state["ready_shown"]) == 1, "the ready dialog follows the download"
    (config_dir, kwargs), *_ = board.state["updates"]
    assert config_dir == board.tmp_path
    assert kwargs["package_path"] == installer_path
    assert kwargs["version"] == NEWER
    meta = json.loads((_package_dir(board.tmp_path) / "package.json").read_text(encoding="utf-8"))
    assert meta["version"] == NEWER and meta["package"] == installer_path.name, "the download is stamped for reuse"
    assert meta["url"] == PACKAGE_URL
    assert meta["size"] == installer_path.stat().st_size, "the completed download's byte length is recorded (B1)"
    assert "installer" not in meta and "unpacked" not in meta, "the installer is stored directly (no archive step)"


async def test_same_version_package_is_reused_without_a_download(board: Any) -> None:
    """A verified direct installer skips the download and goes straight to the ready dialog."""
    installer_path = _make_installer(board.tmp_path)
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer_path)
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [], "an existing verified package is never re-downloaded"
    assert board.state["updates"], "the ready path still starts the update"


async def test_cached_fallback_confirm_without_a_package_notifies(board: Any) -> None:
    """N1: the cached-verdict path has no URL — confirming must say so, not end silently.

    Only the fallback constructs an ``AppUpdate`` with an empty ``download_url``
    (fresh checks always carry one), so this is exactly the "check failed, user
    still clicked 立即更新" path.
    """
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["answers"] = [CONFIRM]  # no "found", so the cached verdict is shown
    board.state["downloads"] = []  # and no ready package: _download is never reached

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["shown"], "the cached verdict still opens the dialog"
    assert app.notifications, "the user is told why nothing happened (peer review N1)"
    assert board.state["downloaded"] == [], "no URL — no download attempt"
    assert board.state["ready_shown"] == [] and board.state["updates"] == []


async def test_ready_dialog_answer_is_the_only_install_trigger(board: Any) -> None:
    package_path = _make_installer(board.tmp_path)
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [None]  # the ready dialog never answered

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["updates"] == [], "no install without the ready dialog's confirm"


async def test_download_failure_notifies_and_never_writes_a_failure_file(board: Any) -> None:
    """Download failures notify and stop; nothing is tallied (revision 32 removed D2)."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [None]  # the download step fails

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert app.notifications, "the user is told the download failed"
    assert board.state["ready_shown"] == [] and board.state["updates"] == []
    assert not (board.tmp_path / "update-failures").exists(), "no failure bookkeeping any more"


def test_package_problem_requires_a_native_installer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Direct-installer shape: only a real native installer header is launchable."""

    def _write(name: str, payload: bytes) -> Path:
        path = tmp_path / name
        path.write_bytes(payload)
        return path

    _pin_platform(monkeypatch, "linux")
    legacy_tar = _write("AIxCoding-999.0.0.tar.gz", b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(legacy_tar) is not None, "a retired archive is not the release shape"

    legacy_zip = _write("AIxCoding-999.0.0.zip", b"PK\x03\x04" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(legacy_zip) is not None, "the retired zip wrapper is refused too"

    tiny = _write("AIxCoding-999.0.0.deb", b"!<arch>\nshort")
    assert flow_module._package_problem(tiny) is not None, "a truncated body is not a package"

    html_as_deb = _write("AIxCoding-999.0.0.deb", b"<html>" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(html_as_deb) is not None, "an HTML page saved as .deb is rejected"

    html_as_rpm = _write("AIxCoding-999.0.0.rpm", b"<html>" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(html_as_rpm) is not None, "the container magic must match the suffix"

    _pin_platform(monkeypatch, "windows")
    legacy_cli = _write("aixcoding-cli.exe", b"MZ" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(legacy_cli) is not None, "the old portable CLI entry is not an installer"


@pytest.mark.parametrize(
    ("os_name", "allowed_suffixes"),
    (
        ("windows", (".exe", ".msi")),
        ("macos", (".pkg",)),
        ("linux", (".deb", ".rpm")),
    ),
)
def test_package_problem_is_platform_scoped(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    os_name: str,
    allowed_suffixes: tuple[str, ...],
) -> None:
    """B2: each OS accepts only its own native installer types."""
    _pin_platform(monkeypatch, os_name)
    for suffix, magic in (
        (".exe", b"MZ"),
        (".msi", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
        (".pkg", b"xar!"),
        (".deb", b"!<arch>\n"),
        (".rpm", b"\xed\xab\xee\xdb"),
    ):
        candidate = tmp_path / f"AIxCoding-999.0.0{suffix}"
        candidate.write_bytes(magic + b"x" * flow_module._MIN_PACKAGE_BYTES)
        if suffix in allowed_suffixes:
            assert flow_module._package_problem(candidate) is None, (os_name, suffix)
        else:
            assert flow_module._package_problem(candidate) is not None, (os_name, suffix)


def test_reuse_rejects_a_legacy_archive_cache(board: Any) -> None:
    """A retired zip/tar.gz cache (and its unpacked tree) is deleted, not launched."""
    meta_dir = _package_dir(board.tmp_path)
    meta_dir.mkdir(parents=True)
    legacy = meta_dir / "AIxCoding-999.0.0.tar.gz"
    legacy.write_bytes(b"x" * flow_module._MIN_PACKAGE_BYTES)
    legacy_unpacked = meta_dir / flow_module._LEGACY_UNPACKED_DIR_NAME
    legacy_unpacked.mkdir()
    (legacy_unpacked / "aixcoding-cli").write_bytes(b"x")
    (meta_dir / "package.json").write_text(
        json.dumps(
            {
                "version": NEWER,
                "package": legacy.name,
                "size": legacy.stat().st_size,
                "installer": "unpacked/aixcoding-cli",
            }
        ),
        encoding="utf-8",
    )

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not legacy.exists() and not (meta_dir / "package.json").exists(), "the bad cache is dropped"
    assert not legacy_unpacked.exists(), "the retired unpacked tree is cleaned up too"


def test_reuse_refuses_a_metadata_path_outside_the_version_dir(board: Any) -> None:
    """Metadata may not point outside its version directory."""
    meta_dir = _package_dir(board.tmp_path)
    meta_dir.mkdir(parents=True)
    outside = board.tmp_path / "evil.deb"
    outside.write_bytes(b"!<arch>\n" + b"x" * 2048)
    (meta_dir / "package.json").write_text(
        json.dumps({"version": NEWER, "package": "../evil.deb"}),
        encoding="utf-8",
    )

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert outside.exists(), "the metadata never points outside its directory"


@pytest.mark.parametrize(
    ("os_name", "filename", "magic"),
    (
        ("linux", "release-installers-linux-v999.0.0.deb", b"!<arch>\n"),
        ("linux", "release-installers-linux-v999.0.0.rpm", b"\xed\xab\xee\xdb"),
        ("macos", "release-installers-darwin-v999.0.0.pkg", b"xar!"),
        ("windows", "release-installers-win32-v999.0.0.exe", b"MZ"),
        ("windows", "release-installers-win32-v999.0.0.msi", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
    ),
)
def test_the_mock_installer_passes_the_client_check(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    os_name: str,
    filename: str,
    magic: bytes,
) -> None:
    """Cross-module pin: the mock serves every supported platform installer shape."""
    _pin_platform(monkeypatch, os_name, config_dir=tmp_path)
    package = tmp_path / filename
    payload = update_server._fake_installer_bytes(package.name)
    assert payload is not None and payload.startswith(magic)
    package.write_bytes(payload)

    assert flow_module._package_problem(package) is None, "mock contract and client validation must agree"


def test_reuse_revalidates_a_truncated_installer(board: Any) -> None:
    """Reuse re-checks the installer each start, so a truncated cache is never launched."""
    installer = _make_installer(board.tmp_path)
    installer.write_bytes(b"!<arch>\n" + b"x" * 8192)
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer)
    installer.write_bytes(b"!<arch>\n")  # truncated after the metadata was written

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not installer.exists(), "the truncated installer is removed so the next start downloads cleanly"


def test_reuse_rejects_a_cache_truncated_above_one_kib(board: Any) -> None:
    """B1: a cache shortened after download fails the recorded-size check even over 1 KiB."""
    installer = _make_installer(board.tmp_path)
    installer.write_bytes(b"!<arch>\n" + b"x" * 8192)
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer)
    installer.write_bytes(b"!<arch>\n" + b"x" * 2048)  # still > 1024 bytes with a valid header

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not installer.exists() and not (installer.parent / "package.json").exists(), (
        "the unverifiable cache is dropped"
    )


def test_reuse_rejects_metadata_without_a_recorded_size(board: Any) -> None:
    """B1: revision-36 metadata (no size) cannot prove completeness and is re-downloaded."""
    installer = _make_installer(board.tmp_path)
    meta = installer.parent / "package.json"
    meta.write_text(json.dumps({"version": NEWER, "package": installer.name}), encoding="utf-8")

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not installer.exists() and not meta.exists(), "the unverifiable cache is deleted so the next start downloads"


def test_reuse_rejects_a_foreign_platform_cache(board: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """B2: a Linux .deb cached on Windows is refused even when the manifest omits platform."""
    _pin_platform(monkeypatch, "windows", config_dir=board.tmp_path)
    installer = _make_installer(board.tmp_path, name="AIxCoding-999.0.0.deb")
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer)

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not installer.exists(), "the wrong-platform installer is dropped"


async def test_truncated_cache_is_dropped_and_downloaded_again(board: Any) -> None:
    """B1: a cache truncated after stamping is rejected, dropped, and downloaded again."""
    stale = _make_installer(board.tmp_path, name="AIxCoding-999.0.0-stale.deb")
    stale.write_bytes(b"!<arch>\n" + b"x" * 8192)
    flow_module._write_package_meta(
        board.tmp_path,
        AppUpdate(version=NEWER, download_url="http://m/fixed.deb"),
        stale,
    )
    stale.write_bytes(b"!<arch>\n" + b"x" * 2048)  # truncated after the metadata was written
    fresh = _make_installer(board.tmp_path, name="AIxCoding-999.0.0.deb")
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/fixed.deb")]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [fresh]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [("http://m/fixed.deb", NEWER)], "the truncated cache is never reused"
    assert not stale.exists(), "the stale truncated package is deleted before re-downloading"
    meta = json.loads((_package_dir(board.tmp_path) / "package.json").read_text(encoding="utf-8"))
    assert meta["package"] == fresh.name and meta["size"] == fresh.stat().st_size
    assert board.state["updates"], "the fresh download reaches the launcher"


async def test_wrong_platform_cache_is_dropped_and_the_corrected_url_downloaded(
    board: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B2: on Windows a same-version .deb cache is cleared and the corrected .exe URL downloaded."""
    _pin_platform(monkeypatch, "windows", config_dir=board.tmp_path)
    wrong = _make_installer(board.tmp_path, name="AIxCoding-999.0.0.deb")
    flow_module._write_package_meta(
        board.tmp_path,
        AppUpdate(version=NEWER, download_url="http://m/test.deb"),
        wrong,
    )
    good = _make_installer(board.tmp_path, name="AIxCoding-999.0.0.exe")
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/fixed.exe")]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [good]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [("http://m/fixed.exe", NEWER)], "the wrong-platform cache is never reused"
    assert not wrong.exists(), "the wrong-platform package is deleted"
    meta = json.loads((_package_dir(board.tmp_path) / "package.json").read_text(encoding="utf-8"))
    assert meta["package"] == good.name and meta["size"] == good.stat().st_size
    assert board.state["updates"], "the corrected platform installer reaches the launcher"


def _fake_download(
    monkeypatch: pytest.MonkeyPatch,
    payload: bytes,
    *,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> None:
    """Serve ``payload`` as a plain identity download body, without a network or an httpx install.

    This fake models an identity response only: ``num_bytes_downloaded`` always
    equals the decoded payload length.  Content-coding cases must go through a
    real ``httpx.MockTransport`` + ``httpx.ByteStream`` response instead.
    """

    class _Response:
        def __init__(self) -> None:
            self.status_code = status_code
            self.headers = httpx.Headers(headers or {})
            self.num_bytes_downloaded = 0

        def raise_for_status(self) -> None:
            pass

        def iter_bytes(self) -> Any:
            self.num_bytes_downloaded = len(payload)
            yield payload

    class _Stream:
        @staticmethod
        def __enter__() -> _Response:
            return _Response()

        @staticmethod
        def __exit__(*_exc: object) -> bool:
            return False

    class _Client:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        @staticmethod
        def __enter__() -> _Client:
            return _Client()

        @staticmethod
        def __exit__(*_exc: object) -> bool:
            return False

        @staticmethod
        def stream(*_args: object, **_kwargs: object) -> _Stream:
            return _Stream()

    monkeypatch.setattr(flow_module.httpx, "Client", _Client)


def test_download_discards_a_package_that_fails_validation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A saved HTML login page must never reach the OS installer."""
    _pin_platform(monkeypatch, "linux", config_dir=tmp_path)
    _fake_download(monkeypatch, b"<html>gateway login</html>")

    assert flow_module._download_package(PACKAGE_URL, tmp_path) is None
    assert not (tmp_path / "AIxCoding-999.0.0.deb").exists(), "the rejected file is deleted, not installed"


@pytest.mark.parametrize(
    ("status_code", "headers"),
    (
        (206, {"Content-Range": "bytes 0-2047/8192"}),
        (200, {"content-range": "bytes 0-2047/8192"}),  # lowercase header must be caught too (N6)
    ),
)
def test_download_rejects_a_partial_response(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    status_code: int,
    headers: dict[str, str],
) -> None:
    """B1: HTTP 206 / Content-Range is a fragment, never a complete installer."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    _fake_download(
        monkeypatch,
        b"MZ" + b"x" * 2048,
        status_code=status_code,
        headers=headers,
    )

    assert flow_module._download_package("http://m/test.exe", tmp_path) is None
    assert not (tmp_path / "test.exe").exists(), "the partial response is not saved as a package"
    assert not list(tmp_path.glob("*.part")), "no temporary file survives the rejection"


def test_download_requests_identity_and_accepts_a_gzip_negotiated_installer(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """N1/B3: ask for ``Accept-Encoding: identity`` and accept the complete plain body.

    The identity request header is a preference that avoids unnecessary
    transport compression.  A server honouring it returns the plain body and the
    installer is saved intact; correctness against a server that ignores the
    preference and gzips anyway is covered by
    ``test_complete_streamed_installer_is_ready_and_reused[gzip]`` (design
    revision 39: raw transfer length is checked via ``num_bytes_downloaded``).
    """
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    payload = b"MZ" + b"\x00" * 8191
    compressed = gzip.compress(payload)
    seen_accept_encoding: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        accept = request.headers.get("accept-encoding", "")
        seen_accept_encoding.append(accept)
        if "gzip" in accept.lower():
            return httpx.Response(
                200,
                headers={"Content-Encoding": "gzip", "Content-Length": str(len(compressed))},
                stream=httpx.ByteStream(compressed),
            )
        return httpx.Response(
            200,
            headers={"Content-Length": str(len(payload))},
            stream=httpx.ByteStream(payload),
        )

    real_client = httpx.Client

    def _client_factory(**kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(**kwargs)

    monkeypatch.setattr(flow_module.httpx, "Client", _client_factory)

    installer = flow_module._download_package("http://m/test.exe", tmp_path)

    assert seen_accept_encoding == ["identity"], "the installer download must not negotiate gzip"
    assert installer == tmp_path / "test.exe" and installer.read_bytes() == payload


@pytest.mark.parametrize("encoding", ["identity", "gzip"])
async def test_complete_streamed_installer_is_ready_and_reused(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    encoding: str,
) -> None:
    """B3: a complete gzip response (HTTPX decodes it) still reaches ready and cache reuse.

    The server/gateway may compress the response even though identity was asked
    for; the transport length must be checked against raw transferred bytes
    (``num_bytes_downloaded``) while the file and metadata ``size`` record the
    decoded installer bytes.  Both encoded and plain 200 must behave the same.
    """
    _ungate(monkeypatch)
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    payload = b"MZ" + b"\x00" * 8190  # 8192 decoded bytes
    body = gzip.compress(payload) if encoding == "gzip" else payload
    headers = {"Content-Length": str(len(body))}
    if encoding == "gzip":
        headers["Content-Encoding"] = "gzip"
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, headers=headers, stream=httpx.ByteStream(body))

    real_client = httpx.Client

    def _client_factory(**kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(**kwargs)

    monkeypatch.setattr(flow_module.httpx, "Client", _client_factory)

    async def _fetch() -> CheckResult:
        return CheckResult(
            CheckOutcome.CANDIDATE,
            AppUpdate(version=NEWER, download_url="http://m/AIxCoding-999.0.0.exe"),
        )

    async def _confirm(app: Any, update: AppUpdate) -> str:
        return CONFIRM

    ready_updates: list[AppUpdate] = []

    async def _ready(app: Any, update: AppUpdate) -> str:
        ready_updates.append(update)
        return CONFIRM

    updates: list[dict[str, Any]] = []

    def _start(config_dir: Any, exit_app: Any, **kwargs: Any) -> bool:
        updates.append(kwargs)
        return True

    monkeypatch.setattr(flow_module, "_fetch_in_background", _fetch)
    monkeypatch.setattr(flow_module, "_ask_confirm", _confirm)
    monkeypatch.setattr(flow_module, "_ask_ready", _ready)
    monkeypatch.setattr(flow_module, "start_update_and_exit", _start)

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert len(requests) == 1 and requests[0].headers["accept-encoding"] == "identity"
    assert len(ready_updates) == 1, "a complete encoded/plain response reaches the ready dialog once"
    installer = _package_dir(tmp_path) / "AIxCoding-999.0.0.exe"
    assert installer.read_bytes() == payload, "the decoded installer bytes are saved intact"
    meta = json.loads((installer.parent / "package.json").read_text(encoding="utf-8"))
    assert meta["package"] == installer.name and meta["size"] == len(payload) == 8192
    assert updates and updates[0]["package_path"] == installer

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert len(requests) == 1, "same-version installer is reused without another download"
    assert len(ready_updates) == 2 and len(updates) == 2


def test_download_clears_a_same_named_directory_before_replacing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """N5: a stale same-name directory must not make every retry fail forever."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    blocked = tmp_path / "test.exe"
    blocked.mkdir()
    (blocked / "stale").write_text("x", encoding="utf-8")
    payload = b"MZ" + b"x" * 2048
    _fake_download(monkeypatch, payload)

    installer = flow_module._download_package("http://m/test.exe", tmp_path)

    assert installer == blocked and blocked.is_file() and blocked.read_bytes() == payload
    assert not list(tmp_path.glob("*.part"))


def test_failed_replace_preserves_an_existing_installer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """B4: a generic replace failure must never delete the target another instance published."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    payload = b"MZ" + b"x" * 2048
    target = tmp_path / "test.exe"
    target.write_bytes(payload)
    _fake_download(monkeypatch, b"MZ" + b"y" * 2048)

    def _locked_replace(self: Path, destination: Path) -> None:
        raise PermissionError("target is locked")

    monkeypatch.setattr(Path, "replace", _locked_replace)

    assert flow_module._download_package("http://m/test.exe", tmp_path) is None
    assert target.read_bytes() == payload, "a failed replace must not touch the existing installer"
    assert not list(tmp_path.glob("*.part")), "only the failing download's own partial is removed"


def test_replace_partial_missing_source_preserves_the_target(tmp_path: Path) -> None:
    """B4: a vanished source partial (another instance won the rename) must not delete target."""
    payload = b"MZ" + b"x" * 2048
    target = tmp_path / "test.exe"
    target.write_bytes(payload)

    with pytest.raises(FileNotFoundError):
        flow_module._replace_partial(tmp_path / "test.exe.other.part", target)

    assert target.read_bytes() == payload


def test_concurrent_downloads_never_delete_the_published_installer(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """B4: interleaved same-version downloads use private partials and keep B valid."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    payload = b"MZ" + b"\x04" * 8190
    _fake_download(monkeypatch, payload)
    a_ready = threading.Event()
    b_finished = threading.Event()
    original_replace = flow_module._replace_partial

    def gated_replace(partial: Path, target: Path) -> None:
        if threading.current_thread().name == "download-A":
            a_ready.set()
            assert b_finished.wait(5), "B must finish while A is paused before its replace"
        original_replace(partial, target)

    monkeypatch.setattr(flow_module, "_replace_partial", gated_replace)
    update = AppUpdate(version=NEWER, download_url="http://m/fixed.exe")
    directory = _package_dir(tmp_path)
    results: dict[str, Path | None] = {}

    def run_a() -> None:
        results["A"] = flow_module._download_package(update.download_url, directory)

    def run_b() -> None:
        path = flow_module._download_package(update.download_url, directory)
        results["B"] = path
        if path is not None:
            flow_module._write_package_meta(tmp_path, update, path)
        b_finished.set()

    thread_a = threading.Thread(target=run_a, name="download-A")
    thread_a.start()
    assert a_ready.wait(5)
    thread_b = threading.Thread(target=run_b, name="download-B")
    thread_b.start()
    thread_a.join(5)
    thread_b.join(5)
    assert not thread_a.is_alive() and not thread_b.is_alive()

    installer = directory / "fixed.exe"
    assert results["B"] == installer and results["A"] == installer
    assert installer.exists() and installer.read_bytes() == payload, "B's published installer survives A"
    meta = json.loads((installer.parent / "package.json").read_text(encoding="utf-8"))
    assert meta["package"] == installer.name and meta["size"] == len(payload) == 8192
    assert flow_module._find_ready_package(tmp_path, update) == installer, "the next start reuses the valid cache"
    assert not list(directory.glob("*.part")), "each task removes only its own temporary file"


def test_download_rejects_a_body_shorter_than_content_length(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """B1: a truncated body is refused even when it still carries the right magic."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    _fake_download(monkeypatch, b"MZ" + b"x" * 2048, headers={"Content-Length": "8192"})

    assert flow_module._download_package("http://m/test.exe", tmp_path) is None
    assert not (tmp_path / "test.exe").exists()
    assert not list(tmp_path.glob("*.part"))


def test_download_rejects_a_foreign_platform_installer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """B2: Windows refuses a Linux .deb even when the manifest omitted artifact.platform."""
    _pin_platform(monkeypatch, "windows", config_dir=tmp_path)
    _fake_download(monkeypatch, b"!<arch>\n" + b"x" * 2048)

    assert flow_module._download_package("http://m/test.deb", tmp_path) is None
    assert not (tmp_path / "test.deb").exists()
    assert not list(tmp_path.glob("*.part"))


def test_download_returns_the_direct_installer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The flow hands the launcher the downloaded installer itself (no archive step)."""
    payload = b"!<arch>\n" + b"x" * 2048
    _fake_download(monkeypatch, payload)

    installer = flow_module._download_package(PACKAGE_URL, tmp_path)

    assert installer == tmp_path / "AIxCoding-999.0.0.deb"
    assert installer is not None and installer.read_bytes() == payload
    assert not list(tmp_path.glob("*.part")), "no partial file is left behind"


def test_download_rejects_a_retired_zip_package(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A backend still handing out the old zip wrapper is refused instead of unpacked."""
    _fake_download(monkeypatch, b"PK\x03\x04" + b"x" * 2048)

    assert flow_module._download_package("http://m/AIxCoding-999.0.0.zip", tmp_path) is None
    assert not (tmp_path / "AIxCoding-999.0.0.zip").exists(), "the retired archive is deleted"


async def test_fresh_check_skips_a_version_the_user_skipped_once(board: Any) -> None:
    """The skip is compared BEFORE the dialog, on the fresh path too (revision 32).

    A server that keeps advertising the skipped version must not re-ask on
    every start just because the answer came from the wire instead of the cache.
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "a skipped version never reaches the dialog"
    assert read_state(board.tmp_path).latest == NEWER, "the answer is still cached for the fallback"


async def test_force_upgrade_overrides_a_skip(board: Any) -> None:
    """``forceUpgrade`` outranks the earlier skip for the same version (owner correction, 2026-12-07).

    The user skipped the version while it was optional; the server later marked
    it mandatory, so the forced dialog must come back (it has no skip button).
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL, force_upgrade=True)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert [item.version for item in board.state["shown"]] == [NEWER], "the forced dialog is shown again"
    assert board.state["shown"][0].force_upgrade is True, "and it is the forced variant"
    assert read_state(board.tmp_path).skipped_version == NEWER, "the recorded skip is left untouched"


async def test_fresh_check_of_the_running_version_shows_nothing(board: Any) -> None:
    """A 200 answer naming the running version is not a candidate (revision 9/32)."""
    board.state["found"] = [AppUpdate(version=CURRENT_VERSION, download_url=PACKAGE_URL)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "the running version is never offered as an update"


async def test_skip_records_the_version(board: Any) -> None:
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [SKIP]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    state = read_state(board.tmp_path)
    assert state.skipped_version == NEWER


async def test_ask_confirm_waits_for_the_startup_modal_to_clear() -> None:
    """The dialog must not race the agent-load modal: it eats every Tab while top (revision 11)."""
    from chrys.app.tui.screens.dialogs.agent_load import AgentLoadDialog

    class _StackApp(_FakeApp):
        def __init__(self, stack: list[object]) -> None:
            super().__init__()
            self._stack = stack
            self.pushed: list[object] = []

        @property
        def screen_stack(self) -> list[object]:
            return self._stack

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    # Covered: _ask_confirm must not push the dialog while an AgentLoadDialog is on the stack.
    app = _StackApp([object(), AgentLoadDialog()])
    ask_task = asyncio.create_task(flow_module._ask_confirm(app, AppUpdate(version=NEWER, download_url="")))
    await asyncio.sleep(0.2)
    assert app.pushed == [], "no dialog while the startup modal covers the stack"

    # The modal clears: the pending _ask_confirm proceeds and pushes.
    app._stack.clear()
    for _ in range(50):
        if app.pushed:
            break
        await asyncio.sleep(0.05)
    ask_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ask_task

    assert len(app.pushed) == 1 and isinstance(app.pushed[0], UpdateConfirmDialog), (
        "the dialog pushes as soon as the stack is clean"
    )


async def test_ask_confirm_pushes_at_once_when_the_stack_is_already_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flow_module, "STARTUP_MODAL_GRACE_SECONDS", 0.0)

    class _CleanApp(_FakeApp):
        def __init__(self) -> None:
            super().__init__()
            self._stack: list[object] = []
            self.pushed: list[object] = []

        @property
        def screen_stack(self) -> list[object]:
            return self._stack

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    app = _CleanApp()
    ask_task = asyncio.create_task(flow_module._ask_confirm(app, AppUpdate(version=NEWER, download_url="")))
    for _ in range(50):
        if app.pushed:
            break
        await asyncio.sleep(0.05)
    ask_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ask_task

    assert len(app.pushed) == 1, "a clean stack shows the dialog without waiting"


async def test_ask_confirm_skips_a_current_version() -> None:
    class _NoPushApp(_FakeApp):
        def __init__(self) -> None:
            super().__init__()
            self.pushed: list[object] = []

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    app = _NoPushApp()
    assert await flow_module._ask_confirm(app, AppUpdate(version=CURRENT_VERSION, download_url="")) is None
    assert app.pushed == [], "the current version never opens the dialog"


# --------------------------------------------------------------------- logging


@contextlib.contextmanager
def _user_decision_spy() -> Any:
    """Capture records on the public update logger (batches/logging-coverage).

    The tree may inherit root's WARNING threshold, which would silently drop
    the INFO records under test -- pin the logger's own level and restore it.
    """
    logger = logging.getLogger("aixcoding.update")
    saved_level = logger.level
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = _Capture()
    handler.setLevel(logging.NOTSET)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(saved_level)


@contextlib.contextmanager
def _detail_spy() -> Any:
    """Capture records on the detail update logger (PR #141 review C2).

    The detail logger emits at custom level 5 (below DEBUG), which root
    thresholds would drop -- pin the logger's own level and restore it.
    """
    logger = logging.getLogger("aixcoding.detail.update")
    saved_level = logger.level
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = _Capture()
    handler.setLevel(logging.NOTSET)
    logger.setLevel(5)
    logger.addHandler(handler)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(saved_level)


async def test_confirm_logs_user_decision_info(board: Any) -> None:
    """Coverage acceptance 2b: confirming the update is a user-facing INFO event."""
    package_path = _make_installer(board.tmp_path, name="AIxCoding-9.9.9.deb", version="9.9.9")
    board.state["found"] = [AppUpdate(version="9.9.9", download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [CONFIRM]

    with _user_decision_spy() as public, _detail_spy() as detail:
        await flow_module._flow(_FakeApp(), _FakeScreen())

    infos = [r.getMessage() for r in public if r.levelno == logging.INFO]
    assert any("已确认自动更新" in m and "9.9.9" in m for m in infos)
    assert board.state["updates"], "the confirm path still starts the update"
    detail_records = [r.getMessage() for r in detail if "已确认自动更新" in r.getMessage()]
    assert detail_records, "PR #141 review C2: the confirm INFO double-writes onto detail"


async def test_skip_logs_user_decision_info(board: Any) -> None:
    """Coverage acceptance 2b: skipping a version is a user-facing INFO event."""
    board.state["found"] = [AppUpdate(version="9.9.9", download_url=PACKAGE_URL)]
    board.state["answers"] = [SKIP]

    with _user_decision_spy() as public, _detail_spy() as detail:
        await flow_module._flow(_FakeApp(), _FakeScreen())

    infos = [r.getMessage() for r in public if r.levelno == logging.INFO]
    assert any("已跳过版本 9.9.9" in m for m in infos)
    assert read_state(board.tmp_path).skipped_version == "9.9.9", "the skip still persists"
    detail_records = [r.getMessage() for r in detail if "已跳过版本" in r.getMessage()]
    assert detail_records, "PR #141 review C2: the skip INFO double-writes onto detail"
