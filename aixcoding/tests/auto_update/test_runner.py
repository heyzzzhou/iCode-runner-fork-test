# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Runner tests: the native-installer wrapper per OS, its failure reporting, the
fake-install escape hatch, and the detached wait-launch order end-to-end (POSIX
only) end-to-end.  The Windows side is asserted structurally — the ``-EncodedCommand``
payload is decoded and inspected, so the "no non-ASCII crosses argv" rule and
the ``WriteConsoleW`` output path are pinned — plus two cases run the real
script on Windows PowerShell 5.1 (the startup handshake and the stderr report).

Design: aixcoding/docs/batches/auto-update/design.md §3.4
"""

from __future__ import annotations

import base64
import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest

from chrys.app.aixcoding.update import runner as runner_module
from chrys.app.aixcoding.update.runner import (
    build_posix_wrapper,
    build_windows_wrapper,
    build_wrapper,
    fake_install_marker_path,
    posix_installer_snippet,
    spawn_wrapper,
    start_update_and_exit,
    windows_installer_snippet,
    wrapper_started_marker_path,
)

WIN32 = sys.platform == "win32"

# POSIX wrapper e2e needs sh; Windows CI decodes the -EncodedCommand script and
# asserts its structure — real-console rendering is the pre-merge smoke (B2).
_NEEDS_SH = pytest.mark.skipif(
    WIN32,
    reason="POSIX wrapper e2e needs sh; Windows CI asserts the decoded script (real console = pre-merge smoke)",
)


def _build(
    tmp_path: Path,
    package: str,
    parent_pid: int,
    *,
    launcher: str = ":",
    version: str = "9.9.9",
) -> list[str]:
    return build_posix_wrapper(
        package,
        version,
        parent_pid,
        fake_install_marker_path(tmp_path),
        wrapper_started_marker_path(tmp_path),
        launcher,
    )


def test_posix_installer_snippet_opens_the_package_like_a_double_click(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    assert posix_installer_snippet("/Users/me/Downloads/AIxCoding-9.9.9.pkg") == (
        f"open {shlex.quote('/Users/me/Downloads/AIxCoding-9.9.9.pkg')}"
    ), "macOS hands the .pkg to Installer.app, which asks for admin rights itself"

    monkeypatch.setattr(sys, "platform", "linux")
    assert posix_installer_snippet("/tmp/AIxCoding-9.9.9.deb") == "xdg-open /tmp/AIxCoding-9.9.9.deb", (
        "Linux hands the .deb to the desktop's package frontend"
    )


def test_posix_installer_snippet_quotes_a_spaced_path() -> None:
    snippet = posix_installer_snippet("/Users/me/My Downloads/AIxCoding 9.9.9.pkg")

    assert "'/Users/me/My Downloads/AIxCoding 9.9.9.pkg'" in snippet, "shlex.quote keeps one shell word"


def test_posix_wrapper_shape(tmp_path: Path) -> None:
    package = str(tmp_path / "AIxCoding-9.9.9.pkg")
    argv = _build(tmp_path, package, 4242)

    assert argv[0:2] == ["sh", "-c"]
    script = argv[2]
    assert "while kill -0 4242 2>/dev/null; do sleep 0.2; done" in script, (
        "the native installer refuses to run while a Chrys instance is alive"
    )
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch"
    assert 'mkdir -p "$(dirname ' in script, "a spaced path must survive the fake-install mkdir"
    assert f"[ -f {shlex.quote(package)} ]" in script, "a vanished package fails before the launch"
    assert script.index("while kill -0") < script.index("AIXCODING_UPDATE_FAKE_INSTALL"), (
        "the fake-install rehearsal also waits for the parent"
    )
    assert script.index("update-wrapper-started") < script.index("while kill -0"), (
        "the wrapper signs in before it starts waiting — the TUI exits on that sign-in (design revision 35 item 14)"
    )
    assert runner_module._PROMPT_HINT in script, "the failure prints the conditional prompt hint (revision 10)"
    assert "exec" not in script, "the wrapper never takes over the terminal"
    assert "update-failures" not in script, "no failure tally any more (revision 32)"
    assert "update-skip-today" not in script, "the wrapper never touches the flow's state files"


def test_posix_wrapper_retires_the_archive_machinery(tmp_path: Path) -> None:
    """Revision 33: no extraction, no packaged CLI, no install subprocess, no log, no relaunch."""
    script = _build(tmp_path, str(tmp_path / "AIxCoding-9.9.9.pkg"), 4242)[2]

    for retired in ("tar ", "unzip", "find ", "rm -rf", "aixcoding-cli", "shasum", "sha256sum"):
        assert retired not in script, f"the archive channel is gone: no {retired!r} left"
    assert "install-fake" not in script and "update-install-log" not in script, "no install log path"


def test_posix_wrapper_silences_the_launcher_and_reports_a_failure(tmp_path: Path) -> None:
    script = _build(tmp_path, str(tmp_path / "AIxCoding-9.9.9.pkg"), 4242, launcher="xdg-open")[2]

    assert "if xdg-open >/dev/null 2>&1; then exit 0; fi" in script, (
        "GTK/dconf chatter must not scroll the shell the user just got back (revision 33)"
    )
    for message in (
        runner_module._MISSING_PACKAGE_MESSAGE,
        runner_module._LAUNCH_FAILED_MESSAGE,
        runner_module._PROMPT_HINT,
    ):
        assert message in script, "both failure paths report the sentence, the package and the hint"


def test_posix_wrapper_scripts_are_valid_shell(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Cheap regression against quote/nesting breakage in the generated script."""
    for platform_hint, launcher in (("linux", "xdg-open"), ("darwin", "open")):
        monkeypatch.setattr(sys, "platform", platform_hint)
        argv = _build(tmp_path, str(tmp_path / "have space/AIxCoding 9.9.9.pkg"), 4242, launcher=launcher)
        target = tmp_path / f"wrapper-{platform_hint}.sh"
        target.write_text(argv[2], encoding="utf-8")

        subprocess.run(["sh", "-n", str(target)], check=True, capture_output=True)


def test_windows_installer_snippet_uses_start_process() -> None:
    snippet = windows_installer_snippet(r"C:\Users\me\Downloads\AIxCoding-9.9.9.exe")

    assert snippet == "Start-Process -FilePath 'C:\\Users\\me\\Downloads\\AIxCoding-9.9.9.exe' -ErrorAction Stop", (
        "Start-Process shows the installer's UI and its UAC prompt"
    )


def test_windows_installer_snippet_doubles_embedded_quotes() -> None:
    assert "it''s" in windows_installer_snippet("C:\\it\\it's\\AIxCoding-9.9.9.exe"), (
        "PowerShell single-quoted literals double embedded quotes"
    )


def test_windows_msi_uses_the_same_start_process_launch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """N2: the accepted ``.msi`` suffix reaches the same launcher string as ``.exe``.

    Real Windows shell-association (msiexec) launch is a documented limitation,
    not exercised here; the command shape is identical.
    """
    package = tmp_path / "AIxCoding-9.9.9.msi"
    snippet = windows_installer_snippet(r"C:\Users\me\Downloads\AIxCoding-9.9.9.msi")
    assert snippet == "Start-Process -FilePath 'C:\\Users\\me\\Downloads\\AIxCoding-9.9.9.msi' -ErrorAction Stop"
    monkeypatch.setattr(sys, "platform", "win32")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    script = _windows_script(argv)
    assert "Start-Process -FilePath" in script and str(package) in script


def test_linux_rpm_uses_xdg_open(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """N2: the accepted ``.rpm`` suffix reaches the same ``xdg-open`` launcher string."""
    package = tmp_path / "AIxCoding-9.9.9.rpm"
    monkeypatch.setattr(sys, "platform", "linux")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    assert argv[0:2] == ["sh", "-c"] and f"xdg-open {shlex.quote(str(package))}" in argv[2]


def _windows_script(argv: list[str]) -> str:
    """Decode the ``-EncodedCommand`` payload back into the script (peer review B2)."""
    assert argv[0:3] == ["powershell", "-NoProfile", "-EncodedCommand"], (
        "the script must travel base64(UTF-16LE), never as ANSI argv text"
    )
    assert argv[3].isascii(), "nothing non-ASCII may cross the process boundary"
    return base64.b64decode(argv[3]).decode("utf-16-le")


def test_windows_wrapper_shape(tmp_path: Path) -> None:
    argv = build_windows_wrapper(
        r"C:\tmp\AIxCoding-9.9.9.exe",
        "9.9.9",
        4242,
        fake_install_marker_path(tmp_path),
        wrapper_started_marker_path(tmp_path),
        windows_installer_snippet(r"C:\tmp\AIxCoding-9.9.9.exe"),
    )

    script = _windows_script(argv)
    assert script.splitlines()[0] == "$ProgressPreference = 'SilentlyContinue'", (
        "the first statement turns progress records off: no `#< CLIXML` noise on redirected stderr (N3)"
    )
    assert script.index("Set-Content -LiteralPath") < script.index("Get-Process -Id 4242"), (
        "the wrapper signs in before it starts waiting — the TUI exits on that sign-in (design revision 35 item 14, N2)"
    )
    assert "New-Item -ItemType Directory -Force -Path (Split-Path -Parent " in script, (
        "the sign-in uses cmdlets only: .NET method calls are blocked in Constrained Language Mode (N2)"
    )
    assert script.count("Write-UpdateMessage ") == 3, (
        "one definition plus one call per report: a report is a single write, never lines split across handles (N4)"
    )
    assert '-join "`r`n"' in script, "the lines of a report are joined into that single write (N4)"
    assert "Get-Process -Id 4242" in script, "wait for the parent first"
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch"
    assert "[IO.File]::Exists('C:\\tmp\\AIxCoding-9.9.9.exe')" in script, (
        "Test-Path would throw DriveNotFound on a dead drive (现场记录 §5 D3)"
    )
    assert "Start-Process -FilePath 'C:\\tmp\\AIxCoding-9.9.9.exe'" in script, (
        "the installer is started, not run inline"
    )
    assert "try { Start-Process" in script, "a launch failure is caught and reported"
    assert runner_module._PROMPT_HINT in script, "the failure prints the conditional prompt hint (revision 10)"
    assert "WriteConsoleW" in script, "user-facing lines bypass the console code page (peer review B2)"
    assert "Write-UpdateMessage" in script, "every line goes through the encoding-proof helper"
    assert "Write-Host" not in script, "Write-Host is code-page dependent — retired with the encoding fix"
    assert "[IO.Directory]::CreateDirectory" in script, (
        "the marker's directory is created first — config_dir may not exist yet (peer review)"
    )
    assert "Add-Content -LiteralPath" in script and "ForEach-Object" not in script, (
        "the fake-install marker is a single append"
    )
    assert "update-failures" not in script, "no failure tally any more (revision 32)"
    assert "update-skip-today" not in script, "the wrapper never touches the flow's state files"
    for retired in ("Expand-Archive", "tar.exe", "Get-FileHash", "aixcoding-cli.exe install", "install-log"):
        assert retired not in script, f"the archive channel is gone: no {retired!r} left"


def test_wrapper_messages_are_chinese() -> None:
    """Wrapper text is Chinese-only (ADR-0010; second review N1).

    The encoding fix makes Chinese readable on any console code page, so the
    copy itself must not be switched to English to work around encoding.
    """
    for name in (
        "_LAUNCH_FAILED_MESSAGE",
        "_MISSING_PACKAGE_MESSAGE",
        "_PACKAGE_HINT",
        "_PROMPT_HINT",
        "_FAKE_INSTALL_NOTICE",
    ):
        message = getattr(runner_module, name)
        assert any("\u4e00" <= char <= "\u9fff" for char in message), f"{name} must stay Chinese: {message!r}"


def test_build_wrapper_selects_the_installer_per_platform(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    package = tmp_path / "AIxCoding-9.9.9.pkg"

    monkeypatch.setattr(sys, "platform", "darwin")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    assert argv[0:2] == ["sh", "-c"] and f"open {shlex.quote(str(package))}" in argv[2]

    monkeypatch.setattr(sys, "platform", "linux")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    assert f"xdg-open {shlex.quote(str(package))}" in argv[2]

    monkeypatch.setattr(sys, "platform", "win32")
    argv = build_wrapper(4242, tmp_path, package.with_suffix(".exe"), "9.9.9")
    assert argv[0] == "powershell" and "Start-Process -FilePath" in _windows_script(argv)


def test_start_update_and_exit_reports_a_spawn_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A wrapper that cannot start leaves the session untouched (False, no exit)."""
    exited: list[bool] = []

    def _raise(_argv: list[str]) -> subprocess.Popen[bytes]:
        raise OSError("no shell")

    monkeypatch.setattr(runner_module, "spawn_wrapper", _raise)

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.pkg",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is False
    assert exited == [], "a spawn failure must not quit the app"


class _SpawnedProcess:
    """A spawned wrapper as ``start_update_and_exit`` sees it: a pid, a liveness poll and a kill."""

    pid = 777

    def __init__(self, *, exit_code: int | None = None) -> None:
        self.exit_code = exit_code
        self.killed = False

    def poll(self) -> int | None:
        return self.exit_code

    def kill(self) -> None:
        self.killed = True
        self.exit_code = -9

    def wait(self, timeout: float | None = None) -> int:
        return self.exit_code or 0


def test_start_update_and_exit_starts_the_wrapper_then_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The TUI exits once the spawned wrapper has written its started marker (design revision 35 item 14, N2)."""
    exited: list[bool] = []
    spawned: list[list[str]] = []

    def _spawn(argv: list[str]) -> _SpawnedProcess:
        spawned.append(argv)
        wrapper_started_marker_path(tmp_path).write_text("started", encoding="utf-8")
        return _SpawnedProcess()

    monkeypatch.setattr(runner_module, "spawn_wrapper", _spawn)
    monkeypatch.setattr(sys, "platform", "linux")

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.deb",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is True
    assert exited == [True], "the TUI exits once the wrapper has signed in"
    assert spawned and "xdg-open" in spawned[0][2], "the wrapper owns the installer launch"
    assert not wrapper_started_marker_path(tmp_path).exists(), "the sign-in marker is removed once read"


def test_start_update_and_exit_removes_a_stale_marker_before_spawning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A marker left by an earlier attempt must not vouch for a wrapper that never runs."""
    stale = wrapper_started_marker_path(tmp_path)
    stale.write_text("started", encoding="utf-8")
    seen_at_spawn: list[bool] = []

    def _spawn(_argv: list[str]) -> _SpawnedProcess:
        seen_at_spawn.append(stale.exists())
        return _SpawnedProcess(exit_code=1)

    monkeypatch.setattr(runner_module, "spawn_wrapper", _spawn)

    started = start_update_and_exit(
        tmp_path,
        lambda: None,
        package_path=tmp_path / "AIxCoding-9.9.9.deb",
        version="9.9.9",
        parent_pid=4242,
    )

    assert seen_at_spawn == [False], "the old marker is gone before the wrapper is spawned"
    assert started is False, "without a fresh sign-in the TUI stays open"


def test_start_update_and_exit_keeps_the_session_when_the_wrapper_dies_early(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A wrapper blocked before its first statement exits without signing in: no exit."""
    exited: list[bool] = []

    monkeypatch.setattr(runner_module, "spawn_wrapper", lambda _argv: _SpawnedProcess(exit_code=1))

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.exe",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is False
    assert exited == [], "a wrapper that never signed in must not quit the app"


def test_start_update_and_exit_stops_a_wrapper_that_never_signs_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A silent wrapper is killed at the timeout and the session stays open."""
    exited: list[bool] = []
    monkeypatch.setattr(runner_module, "WRAPPER_STARTED_TIMEOUT_SECONDS", 0.0)
    process = _SpawnedProcess()

    monkeypatch.setattr(runner_module, "spawn_wrapper", lambda _argv: process)

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.exe",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is False
    assert exited == []
    assert process.killed, "the silent wrapper is stopped, not left running behind the TUI"


def _cleanup(parent: subprocess.Popen[bytes], wrapper: subprocess.Popen[bytes]) -> None:
    """Best-effort reaping of the stand-in parent and the wrapper under test."""
    if parent.poll() is None:
        parent.kill()
    if wrapper.poll() is None:
        wrapper.kill()


def _finish(parent: subprocess.Popen[bytes], wrapper: subprocess.Popen[bytes]) -> int:
    parent.terminate()
    parent.wait(timeout=10)
    try:
        return wrapper.wait(timeout=30)
    finally:
        _cleanup(parent, wrapper)


def _run(argv: list[str]) -> tuple[int, str]:
    """Run a wrapper with a dead parent pid and return (exit code, stderr text)."""
    wrapper = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        _out, err = wrapper.communicate(timeout=30)
        return wrapper.returncode or 0, (err or b"").decode("utf-8", errors="replace")
    finally:
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()


@_NEEDS_SH
def test_wrapper_signs_in_before_the_parent_exits(tmp_path: Path) -> None:
    """The started marker is written at once, while the parent is still alive (design revision 35 item 14)."""
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)
    started = wrapper_started_marker_path(tmp_path)

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), parent.pid, launcher=":"))
        for _ in range(100):
            if started.is_file():
                break
            time.sleep(0.05)
        assert started.is_file(), "the wrapper reports in before it starts waiting for the parent"
        assert parent.poll() is None, "the parent was still alive: the wait loop had not passed yet"
    finally:
        _cleanup(parent, wrapper)


@_NEEDS_SH
def test_wrapper_launches_the_package_after_the_parent_exits(tmp_path: Path) -> None:
    """Wait for the parent, then start the installer exactly once (revision 33)."""
    launched = tmp_path / "launched"
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)
    launcher = f"sh -c 'echo ok > {shlex.quote(str(launched))}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), parent.pid, launcher=launcher))
        assert not launched.exists(), "the wrapper must not launch before the parent exits"
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code == 0
    assert launched.exists(), "the installer is started once the app is gone"
    assert not (tmp_path / "update-failures").exists(), "nothing writes a failure tally any more"


@_NEEDS_SH
def test_wrapper_reports_a_missing_package(tmp_path: Path) -> None:
    """A package path that does not exist fails before the launch, printing why."""
    launched = tmp_path / "launched"
    missing = tmp_path / "missing" / "AIxCoding-9.9.9.pkg"
    launcher = f"sh -c 'echo bad > {shlex.quote(str(launched))}'"

    argv = _build(tmp_path, str(missing), 999999, launcher=launcher)  # a dead pid: no wait
    exit_code, captured = _run(argv)

    assert exit_code != 0
    assert runner_module._MISSING_PACKAGE_MESSAGE in captured
    assert str(missing) in captured, "the user is told which file is missing"
    assert runner_module._PROMPT_HINT in captured
    assert not launched.exists(), "a missing package never launches anything"
    assert not (tmp_path / "update-failures").exists(), "no tally is written (revision 32)"


@_NEEDS_SH
def test_wrapper_reports_a_launch_failure(tmp_path: Path) -> None:
    """A launcher that exits non-zero reports the failure, the path and the hint."""
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)

    argv = _build(tmp_path, str(package), 999999, launcher="false")
    exit_code, captured = _run(argv)

    assert exit_code != 0
    assert runner_module._LAUNCH_FAILED_MESSAGE in captured
    assert str(package) in captured, "the user can double-click the package themselves"
    assert runner_module._PROMPT_HINT in captured


@_NEEDS_SH
def test_wrapper_fake_install_marks_and_skips_the_launcher(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """AIXCODING_UPDATE_FAKE_INSTALL=1: marker instead of a launch, exit 0."""
    monkeypatch.setenv("AIXCODING_UPDATE_FAKE_INSTALL", "1")
    launched = tmp_path / "launched"
    marker = fake_install_marker_path(tmp_path)
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)
    launcher = f"sh -c 'echo ok > {shlex.quote(str(launched))}'"

    argv = _build(tmp_path, str(package), 999999, launcher=launcher)
    exit_code, captured = _run(argv)

    assert exit_code == 0, "the fake install is a success path"
    assert marker.exists() and "9.9.9" in marker.read_text(encoding="utf-8")
    assert runner_module._FAKE_INSTALL_NOTICE in captured
    assert not launched.exists(), "the installer never runs — a developer's real install is untouched"


@_NEEDS_SH
def test_wrapper_fake_install_rehearses_without_the_package(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The rehearsal branch is checked before the file probe: no package needed."""
    monkeypatch.setenv("AIXCODING_UPDATE_FAKE_INSTALL", "1")
    marker = fake_install_marker_path(tmp_path)

    exit_code, _captured = _run(_build(tmp_path, str(tmp_path / "missing.pkg"), 999999, launcher="false"))

    assert exit_code == 0, "the fake-install branch exits before the file probe"
    assert marker.exists()


# R13 test exemption, owner-approved 2026-12-09 (auto-update design.md, revision
# log entry for that date, item 14): the real-PowerShell 5.1 console exists on
# Windows only, and the -EncodedCommand script cannot be run equivalently on
# POSIX. Legitimate path already tried: the structural assertions on the
# decoded script (test_windows_wrapper_shape) are exhausted; they cannot pin
# the handshake timing or the "#< CLIXML" noise on stderr, which only the real
# interpreter can evidence.
_NEEDS_POWERSHELL = pytest.mark.skipif(
    not WIN32,
    reason="real PowerShell 5.1 wrapper e2e needs the Windows console (R13 exemption, design revision 35 item 14)",
)


def _windows_e2e_argv(tmp_path: Path, package: Path, parent_pid: int) -> list[str]:
    return build_windows_wrapper(
        str(package),
        "9.9.9",
        parent_pid,
        fake_install_marker_path(tmp_path),
        wrapper_started_marker_path(tmp_path),
        windows_installer_snippet(str(package)),
    )


def _reap(*processes: subprocess.Popen[bytes] | None) -> None:
    for process in processes:
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=30)


@_NEEDS_POWERSHELL
def test_windows_wrapper_signs_in_before_the_parent_exits(tmp_path: Path) -> None:
    """The real wrapper reports in at once and then waits for the live parent (design revision 35 item 14, N2)."""
    started = wrapper_started_marker_path(tmp_path)
    missing = tmp_path / "missing" / "AIxCoding-9.9.9.exe"
    parent = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    wrapper = None
    try:
        wrapper = subprocess.Popen(
            _windows_e2e_argv(tmp_path, missing, parent.pid),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for _ in range(300):  # up to 15 s: PowerShell start-up plus the Add-Type compile
            if started.is_file():
                break
            time.sleep(0.05)

        assert started.is_file(), "the wrapper signs in while the TUI is still alive"
        assert wrapper.poll() is None, "the wrapper then waits for the parent"
    finally:
        _reap(parent, wrapper)


@_NEEDS_POWERSHELL
def test_windows_wrapper_reports_a_missing_package_without_clixml_noise(tmp_path: Path) -> None:
    """A dead parent and no package: exit 1, three lines on stderr and no ``#< CLIXML`` (N3/N4).

    Under redirection the output goes through the ``[Console]`` fallback, whose
    encoding is the console code page: the Chinese sentences are readable only
    on a console that can represent them (the 936 manual smoke), so this test
    pins the shape and the noise, not the Chinese text.
    """
    missing = tmp_path / "missing" / "AIxCoding-9.9.9.exe"
    started = wrapper_started_marker_path(tmp_path)

    result = subprocess.run(
        _windows_e2e_argv(tmp_path, missing, 999999),  # not a multiple of 4: never a Windows pid
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 1
    assert started.is_file(), "the wrapper signed in before it reported"
    stderr = result.stderr.decode("ascii", errors="replace")
    assert "#< CLIXML" not in stderr, "no progress records on redirected stderr (N3)"
    lines = [line for line in stderr.splitlines() if line.strip()]
    assert len(lines) == 3, f"sentence, package, hint -- one report and nothing else: {lines!r}"
    assert missing.name in lines[1], "the second line names the package the user can double-click"


def test_spawn_wrapper_detaches_without_blocking(tmp_path: Path) -> None:
    marker = tmp_path / "touched"
    # A Python child, not `sh -c`: a POSIX shell eats the backslashes in a
    # Windows tmp_path (PR #119). The point under test is the detach itself.
    process = spawn_wrapper(
        [
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(marker)!r}).write_text('ok', encoding='utf-8')",
        ]
    )
    try:
        assert process.pid > 0
        for _ in range(100):
            if marker.exists():
                break
            time.sleep(0.05)
        assert marker.exists(), "the detached wrapper keeps running to completion"
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
