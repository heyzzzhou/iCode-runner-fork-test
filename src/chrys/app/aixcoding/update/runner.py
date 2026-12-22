# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exit-and-launch-the-installer orchestration (design §3.4, revisions 33/34/36).

"Update now" hands the work to a detached wrapper process and exits the TUI:
the native installer refuses to run while a Chrys instance is alive, so the
wrapper first waits for this process to disappear, then starts the installer
the way a double-click would — macOS ``open <pkg>``, Linux ``xdg-open <deb>``,
Windows ``Start-Process <exe>``.  The package given here is the native
installer downloaded and verified directly by ``flow``, never by this wrapper.
From that moment the OS installer owns the flow (privilege prompt, wizard,
progress): Chrys does not install, does not watch, does not judge success and
does not relaunch; the user reopens the app when the wizard is done.

The archive channel is retired together with its machinery: no extraction, no
"find the packaged ``aixcoding-cli``", no ``install`` subprocess, no install
log, no relaunch argv (revision 33 supersedes revisions 21 and 25-30 for the
packaging side).  What the installer does afterwards — upgrade in place,
remove the previous version, ask for administrator rights — belongs to the
installer and the user; this module neither knows nor judges it.

A launch failure prints the failure sentence, the package path and the
conditional prompt hint, then exits 1 (design Q4: report and stop — revision
32 retired the failure tally, so the next start simply checks again).
``AIXCODING_UPDATE_FAKE_INSTALL=1`` rehearses the chain without launching
anything: it records the version in the marker file, prints the fake-install
notice with the package path, and exits 0, so a developer's real installation
is never touched.

Startup handshake (design revision 35, item 14, second review N2): a hardened Windows
host may block ``-EncodedCommand`` or ``Add-Type`` before the script's first
statement runs, and a silently dead wrapper would leave the user with a
closed app and no installer.  So the wrapper's very first action is to write
a started marker, and ``start_update_and_exit`` exits the TUI only once that
marker shows up; a wrapper that dies or stays silent is stopped and the
session is left untouched.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import base64
import logging
import os
import shlex
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree (ADR-0017, DEVELOPMENT.md §9) -- a wrapper that fails to
# start right after the user chose "update now" is a user-facing ERROR.
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

if TYPE_CHECKING:
    from collections.abc import Callable

#: User-facing copy stays Chinese (ADR-0010: customization-surface text is
#: Chinese-only; owner ruling 2026-12-09, second review N1).  Readability is
#: the wrapper's job, not a reason to change language: the script travels
#: base64-encoded (ASCII argv) and the Windows side writes through
#: ``WriteConsoleW``, which ignores the console code page.
_LAUNCH_FAILED_MESSAGE = "无法启动安装程序，请手动双击下方安装包完成安装。"
_MISSING_PACKAGE_MESSAGE = "安装包不存在（可能已被清理），请重新发起更新。"
_PACKAGE_HINT = "安装包：{path}"
# The wrapper outlives the TUI detached, so whether this hint lands before or
# after the shell's prompt is a race: phrase it conditionally (the prompt may
# already be on screen) — owner decision, design revision 10.
_PROMPT_HINT = "如未出现命令提示符，请按回车返回命令行。"
_FAKE_INSTALL_NOTICE = "假安装：未启动安装程序。"

#: How long the TUI waits for the wrapper's started marker before giving up on
#: the wrapper (PowerShell needs well under a second; slow managed hosts more).
WRAPPER_STARTED_TIMEOUT_SECONDS = 10.0
_WRAPPER_STARTED_POLL_SECONDS = 0.05
#: The Windows line separator, as a PowerShell string (N4: one report is one write).
_PS_NEWLINE = '"`r`n"'


def _ps_quote(value: str) -> str:
    """A PowerShell single-quoted literal: embedded single quotes double."""
    return "'" + value.replace("'", "''") + "'"


def _ps_encoded_command(script: str) -> str:
    """The ``-EncodedCommand`` payload: base64 of the UTF-16LE script.

    With the script in this form the process boundary carries ASCII only, so no
    console/ANSI code page is involved in argv and PowerShell decodes the UTF-16
    itself (design revision 35, peer review B2).  ``powershell.exe`` 5.1 and
    ``pwsh`` both accept it; the 32K command-line limit leaves ample room for
    this script.
    """
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


#: PowerShell prelude for the Windows wrapper.  Every user-facing line goes
#: through ``WriteConsoleW``, which writes UTF-16 straight to the console handle
#: and ignores the console code page (936 / 65001 / 437); when the console is
#: redirected or absent the call fails and the ``[Console]`` fallback takes over.
#: Both halves are best-effort by design: a hardened host that blocks ``Add-Type``
#: still prints through the fallback (design revision 35, peer review B2).
#: ``$ProgressPreference`` is the script's first statement: a wrapper writing to
#: redirected stderr must not emit ``#< CLIXML`` progress records (design revision
#: 35, item 14, second review N3).
_WINDOWS_CONSOLE_PRELUDE = r"""
$ProgressPreference = 'SilentlyContinue'
function Write-UpdateMessage([string]$text, [bool]$toError) {
    try {
        if (-not ('AIxCoding.ConsoleIo' -as [type])) {
            Add-Type -Namespace AIxCoding -Name ConsoleIo -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true)]
public static extern System.IntPtr GetStdHandle(int nStdHandle);
[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern bool WriteConsoleW(System.IntPtr h, string s, int len, out int written, System.IntPtr reserved);
'@
        }
        $handle = [AIxCoding.ConsoleIo]::GetStdHandle($(if ($toError) { -12 } else { -11 }))
        $line = $text + "`r`n"
        $written = 0
        if ([AIxCoding.ConsoleIo]::WriteConsoleW($handle, $line, $line.Length, [ref]$written, [IntPtr]::Zero)) {
            return
        }
    } catch { }
    if ($toError) { [Console]::Error.WriteLine($text) } else { [Console]::Out.WriteLine($text) }
}
""".strip()


def posix_installer_snippet(package_path: str) -> str:
    """The sh command that starts the installer the way a double-click would.

    macOS hands the ``.pkg`` to Installer.app (which asks for administrator
    rights itself); Linux hands the ``.deb`` to the desktop's package frontend
    through ``xdg-open``.  A minimal/headless box has no handler — the wrapper
    then prints the path and stops, which is the documented downgrade.
    """
    quoted = shlex.quote(package_path)
    if sys.platform == "darwin":
        return f"open {quoted}"
    return f"xdg-open {quoted}"


def windows_installer_snippet(package_path: str) -> str:
    """The PowerShell expression that starts the ``.exe`` installer (UI/UAC shown)."""
    return f"Start-Process -FilePath {_ps_quote(package_path)} -ErrorAction Stop"


def build_posix_wrapper(
    package_path: str,
    version: str,
    parent_pid: int,
    fake_marker: Path,
    started_marker: Path,
    launcher: str,
) -> list[str]:
    """The sh wrapper: sign in, wait for the parent, start the installer, exit.

    The started marker (``$$``) is written before anything else, so the TUI
    knows the script is really running before it exits (design revision 35, item 14).

    ``launcher`` is the double-click equivalent (``open`` / ``xdg-open``),
    injected so tests can assert the exact command without a desktop session.
    Nothing is captured and nothing is judged after the launch: the process
    belongs to the OS installer once it starts.
    """
    marker = shlex.quote(str(fake_marker))
    package = shlex.quote(package_path)
    version_literal = shlex.quote(version)
    package_hint = shlex.quote(_PACKAGE_HINT.format(path=package_path))
    missing = f"echo {_MISSING_PACKAGE_MESSAGE!r} >&2; echo {package_hint} >&2; echo {_PROMPT_HINT!r} >&2; exit 1"
    failed = f"echo {_LAUNCH_FAILED_MESSAGE!r} >&2; echo {package_hint} >&2; echo {_PROMPT_HINT!r} >&2; exit 1"
    statements = [
        f'mkdir -p "$(dirname {shlex.quote(str(started_marker))})" 2>/dev/null; echo $$ > {shlex.quote(str(started_marker))}',
        f"while kill -0 {parent_pid} 2>/dev/null; do sleep 0.2; done",
        (
            f'if [ "$AIXCODING_UPDATE_FAKE_INSTALL" = "1" ]; then '
            f'mkdir -p "$(dirname {marker})"; printf \'%s %s\\n\' "$(date +%s)" {version_literal} >> {marker}; '
            f"echo {_FAKE_INSTALL_NOTICE!r} {package_hint} >&2; "
            "exit 0; fi"
        ),
        f"[ -f {package} ] || {{ {missing}; }}",
        # The launcher's own chatter (GTK/dconf warnings, xdg-open notices)
        # must not scroll the shell the user just got back; only a non-zero
        # exit is worth reporting.
        f"if {launcher} >/dev/null 2>&1; then exit 0; fi",
        failed,
    ]
    return ["sh", "-c", "\n".join(statements)]


def build_windows_wrapper(
    package_path: str,
    version: str,
    parent_pid: int,
    fake_marker: Path,
    started_marker: Path,
    launcher: str,
) -> list[str]:
    """The PowerShell wrapper: sign in, wait for the parent, start the ``.exe`` installer.

    Delivery and output are both encoding-proof (design revision 35, peer review
    B2): the script travels as ``-EncodedCommand`` (ASCII argv, UTF-16 inside) and
    every user-facing line goes through ``WriteConsoleW`` (console code page
    ignored).  Each report is one call (revision 35, item 14, second review N4): lines
    written separately to the stdout and stderr handles may be reordered once
    redirected, so a report is joined with newlines and written once, to stderr.
    ``Start-Process`` detaches the installer into its own UI (UAC/SmartScreen
    prompts are the user's business); the wrapper does not wait for it, does
    not read an exit code and does not relaunch.
    """
    marker = _ps_quote(str(fake_marker))
    package = _ps_quote(package_path)
    version_literal = _ps_quote(version)
    package_hint = _ps_quote(_PACKAGE_HINT.format(path=package_path))
    # Cmdlets only (``New-Item`` / ``Set-Content``, ``Split-Path``): .NET method
    # calls are blocked in PowerShell's Constrained Language Mode, where cmdlets
    # still run -- the sign-in must not depend on what a hardened host forbids.
    sign_in = (
        f"try {{ New-Item -ItemType Directory -Force -Path (Split-Path -Parent {_ps_quote(str(started_marker))}) | Out-Null; "
        f"Set-Content -LiteralPath {_ps_quote(str(started_marker))} -Value 'started' -ErrorAction Stop }} catch {{ }}"
    )
    missing = (
        f"Write-UpdateMessage (@({_ps_quote(_MISSING_PACKAGE_MESSAGE)}, {package_hint}, {_ps_quote(_PROMPT_HINT)}) "
        f"-join {_PS_NEWLINE}) $true; exit 1"
    )
    failed = (
        "Write-UpdateMessage ((@("
        f"{_ps_quote(_LAUNCH_FAILED_MESSAGE)}, $_.Exception.Message, {package_hint}, {_ps_quote(_PROMPT_HINT)}"
        f") | Where-Object {{ $_ }}) -join {_PS_NEWLINE}) $true; exit 1"
    )
    statements = [
        sign_in,
        f"while (Get-Process -Id {parent_pid} -ErrorAction SilentlyContinue) {{ Start-Sleep -Milliseconds 200 }}",
        (
            f"if ($env:AIXCODING_UPDATE_FAKE_INSTALL -eq '1') {{ "
            f"try {{ [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName({marker})) | Out-Null; "
            f"Add-Content -LiteralPath {marker} -Value ((Get-Date -Format o) + ' ' + {version_literal}) "
            f"-ErrorAction SilentlyContinue }} catch {{ }}; "
            f"Write-UpdateMessage ({_ps_quote(_FAKE_INSTALL_NOTICE)} + ' ' + {package_hint}) $false; "
            "exit 0 }"
        ),
        f"if (-not [IO.File]::Exists({package})) {{ {missing} }}",
        f"try {{ {launcher} }} catch {{ {failed} }}",
    ]
    script = "\n".join([_WINDOWS_CONSOLE_PRELUDE, *statements])
    return ["powershell", "-NoProfile", "-EncodedCommand", _ps_encoded_command(script)]


def build_wrapper(
    parent_pid: int,
    config_dir: Path,
    package_path: Path,
    version: str,
) -> list[str]:
    """The detached wrapper's argv for this platform (design §3.4, revision 33)."""
    marker = fake_install_marker_path(config_dir)
    started_marker = wrapper_started_marker_path(config_dir)
    if sys.platform == "win32":
        return build_windows_wrapper(
            str(package_path),
            version,
            parent_pid,
            marker,
            started_marker,
            windows_installer_snippet(str(package_path)),
        )
    return build_posix_wrapper(
        str(package_path), version, parent_pid, marker, started_marker, posix_installer_snippet(str(package_path))
    )


def fake_install_marker_path(config_dir: Path) -> Path:
    """The marker the fake-install knob appends to."""
    return config_dir / "update-fake-install-ok"


def wrapper_started_marker_path(config_dir: Path) -> Path:
    """The file the wrapper writes first, as proof that its script is running."""
    return config_dir / "update-wrapper-started"


def spawn_wrapper(argv: list[str]) -> subprocess.Popen[bytes]:
    """Detach the wrapper so it outlives the TUI, keeping this terminal for its output."""
    if sys.platform == "win32":
        # Same console (the output stays visible after the TUI exits), own
        # process group (Ctrl+C in the terminal does not cut the update short).
        return subprocess.Popen(argv, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    # New session: survives the TUI's death, keeps the inherited stdout.
    # The argv is built in this module, never from user input (the directory-level
    # S603 exemption in pyproject.toml is registered as C173).
    return subprocess.Popen(argv, stdin=subprocess.DEVNULL, start_new_session=True)


def _stop_wrapper(process: subprocess.Popen[bytes]) -> None:
    """Kill a wrapper that failed the handshake and reap it, best effort."""
    try:
        process.kill()
        process.wait(timeout=5)
    except OSError, subprocess.TimeoutExpired:
        pass


def _await_wrapper_started(process: subprocess.Popen[bytes], started_marker: Path) -> str | None:
    """Wait for the wrapper's started marker; None once it is there, else why it never came."""
    deadline = time.monotonic() + WRAPPER_STARTED_TIMEOUT_SECONDS
    while True:
        if started_marker.is_file():
            return None
        exit_code = process.poll()
        if exit_code is not None:
            return f"更新助手报到前已退出（退出码 {exit_code}）"
        if time.monotonic() >= deadline:
            _stop_wrapper(process)
            return f"更新助手 {WRAPPER_STARTED_TIMEOUT_SECONDS:g} 秒内未报到，已终止"
        time.sleep(_WRAPPER_STARTED_POLL_SECONDS)


def start_update_and_exit(
    config_dir: Path,
    exit_app: Callable[[], object],
    *,
    package_path: Path,
    version: str = "",
    parent_pid: int | None = None,
) -> bool:
    """Spawn the detached wrapper, wait for its sign-in and exit the TUI; False when it never signed in.

    ``exit_app`` is expected to be ``ChrysApp.exit``; it runs only after the
    wrapper has written its started marker, so neither a spawn failure nor a
    wrapper that a hardened host blocked before its first statement leaves the
    user with a closed app and no installer.  There is no session to restore:
    the flow no longer relaunches the TUI.
    """
    pid = os.getpid() if parent_pid is None else parent_pid
    started_marker = wrapper_started_marker_path(config_dir)
    try:
        # A leftover marker would vouch for a wrapper that never ran.
        started_marker.unlink(missing_ok=True)
        argv = build_wrapper(pid, config_dir, package_path, version)
        process = spawn_wrapper(argv)
    except Exception:
        _log.error("自动更新启动失败：更新助手未能启动，本次不会退出程序。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新启动失败：更新助手未能启动，本次不会退出程序。", exc_info=True)
        return False
    not_started = _await_wrapper_started(process, started_marker)
    if not_started is not None:
        _log.error("自动更新启动失败：更新助手未能启动，本次不会退出程序。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新启动失败（pid %s）：%s", process.pid, not_started)
        return False
    with suppress(OSError):
        started_marker.unlink(missing_ok=True)
    _detail_log.log(_DETAIL_LEVEL, "更新助手已报到（pid %s）：%s", process.pid, argv)
    exit_app()
    return True
