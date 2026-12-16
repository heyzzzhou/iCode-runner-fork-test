# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exercise Windows Setup helpers with isolated directories and no user registry writes."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "release/windows-setup"
SETUP = (SCRIPTS / "setup.iss").read_text(encoding="utf-8")
VERIFY = (SCRIPTS / "verify-install.ps1").read_text(encoding="utf-8")


def exercise_windows_helper(tmp_path: Path, script: str) -> None:
    # Each contract also exercises the Windows-specific file and process APIs on native runners.
    if sys.platform != "win32":
        return
    probe = tmp_path / "probe.ps1"
    probe.write_text(
        "$ErrorActionPreference='Stop'\n. (Join-Path $env:SETUP_SCRIPTS 'maintenance.ps1')\n" + script,
        encoding="utf-8-sig",
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(probe)],
        env={**os.environ, "SETUP_SCRIPTS": str(SCRIPTS), "LOCALAPPDATA": str(tmp_path), "PYAPP_INSTALL_DIR_CHRYS": ""},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=45,
        check=False,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")


def test_repair_scope(tmp_path: Path) -> None:
    assert "(Code = 42) and not WizardSilent and not RepairAttempted" in SETUP
    assert SETUP.index("RepairAttempted := True") < SETUP.index("Params + ' -Repair'")
    assert SETUP.count("Params + ' -Repair'") == 1
    assert "Get-RepairId $err $productVersion" in VERIFY
    exercise_windows_helper(
        tmp_path,
        r"""
$root = "$env:LOCALAPPDATA\pyapp\data\chrys\17758\0.38.0"
$py = "$root\python"
$null = New-Item -ItemType Directory -Path $py
$lock = "$env:LOCALAPPDATA\pyapp\cache\locks\installation-chrys-17758-0.38.0"
$null = New-Item -ItemType File -Path $lock -Force
$msg = "Error: unable to create Chrys runtime alias $py\chrys-runtime.exe from $py\python.exe (os error 2)"
if ((Get-RepairId $msg '0.38.0') -ne '17758') { throw 'Expected repair' }
if (Get-RepairId ($msg.Replace('error 2','error 5') + ' (os error 2)') '0.38.0') { throw 'Unrelated error' }
$real = $msg.Replace(' (os error 2)', "\nCaused by:\n    File not found (os error 2)").Replace('\n',[Environment]::NewLine)
if ((Get-RepairId $real '0.38.0') -ne '17758') { throw 'Expected multiline diagnostic' }
foreach ($bad in @($msg.Replace('error 2','error 5'), $msg.Replace('17758','..\17758'),
                    $msg.Replace('0.38.0','0.37.0'), $msg.Replace('from ', 'from ..\'))) {
    if (Get-RepairId $bad '0.38.0') { throw 'Unsafe repair' }
}
$handle = [IO.File]::Open($lock, 'Open','ReadWrite','None')
try {
    try { Move-BrokenRuntime '17758' '0.38.0' } catch { $blocked = $true }
    if (!$blocked -or !(Test-Path $py)) { throw 'Concurrent install' }
} finally { $handle.Dispose() }
$backup = Move-BrokenRuntime '17758' '0.38.0'
if ((Test-Path $root) -or !(Test-Path "$backup\python")) { throw 'Wrong backup' }
$null = New-Item -ItemType File -Path "$py\python.exe" -Force
if (Get-RepairId $msg '0.38.0') { throw 'Healthy interpreter' }
""",
    )


def test_uninstall_ownership(tmp_path: Path) -> None:
    assert "AppId=AIxCoding.CLI.User" in SETUP
    assert "Uninstallable=yes" in SETUP
    assert "CurUninstallStep = usUninstall" in SETUP
    assert VERIFY.index("Invoke-OfflineCommand $Payload 'install'") < VERIFY.index("WriteAllText($pending")
    exercise_windows_helper(
        tmp_path,
        r"""
$bin = "$env:LOCALAPPDATA\chrys\bin"
$null = New-Item -ItemType Directory -Path $bin
Set-Content "$bin\chrys.exe" 'owned'
$hash = Get-FileSha256 "$bin\chrys.exe"
Set-Content "$bin\aixcoding-cli.exe" 'changed'
Set-Content "$bin\aixcoding.exe" 'other'
Remove-OwnedCommands $bin $hash
if ((Test-Path "$bin\chrys.exe") -or !(Test-Path "$bin\aixcoding-cli.exe") -or
    !(Test-Path "$bin\aixcoding.exe")) { throw 'Ownership violated' }
if ((Remove-PathEntry "X;$bin;Y;$bin-extra" $bin) -ne "X;Y;$bin-extra") { throw 'PATH damaged' }
""",
    )


def test_install_diagnostics(tmp_path: Path) -> None:
    assert "RecordEvent('starting')" in SETUP
    assert "StandardError.ReadToEndAsync()" in VERIFY
    exercise_windows_helper(
        tmp_path,
        r"""
$log = "$env:LOCALAPPDATA\setup.log"
$detail = Protect-SetupText "os error 2 Token=hidden"
if ($detail -match 'hidden' -or $detail -notmatch 'os error 2') { throw 'Unsafe message' }
if ((Protect-SetupText '{"token":"secret-value"}') -match 'secret-value') { throw 'Unsafe JSON' }
$detail = Protect-SetupText '  - PID 123: aixcoding-cli.exe - private-arguments'
if ($detail -match 'private-arguments') { throw 'Unsafe command line' }
Write-SetupLog $log 'install exit=1 os error 2'
Write-SetupLog $log 'retry exit=0'
if ([IO.File]::ReadAllText($log) -notmatch '(?s)os error 2.*retry exit=0') { throw 'Missing history' }
""",
    )
