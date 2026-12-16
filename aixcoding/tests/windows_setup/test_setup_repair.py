# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exercise Windows Setup helpers with isolated directories and no user registry writes."""

from __future__ import annotations

import os
import struct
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
    legacy = bytearray(512)
    legacy[:2] = b"MZ"
    struct.pack_into("<I", legacy, 60, 128)
    struct.pack_into("<4sH", legacy, 128, b"PE\0\0", 0x8664)
    (tmp_path / "legacy.bin").write_bytes(legacy + b"PYAPP chrys-runtime.exe")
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


def test_legacy_install(tmp_path: Path) -> None:
    assert "(Code = 43) and not WizardSilent" in SETUP
    assert SETUP.index("Params := Params + ' -ConfirmLegacy'") < SETUP.index("Params + ' -Repair'")
    assert VERIFY.index("Get-LegacyInstallHash") < VERIFY.index("Move-BrokenRuntime")
    exercise_windows_helper(
        tmp_path,
        r"""
$bin = "$env:LOCALAPPDATA\chrys\bin"
$null = New-Item -ItemType Directory -Path $bin
$exe = "$bin\chrys.exe"
$alias = "$bin\aixcoding-cli.exe"
$new = 'A' * 64
function Expect-Rejection([scriptblock]$Operation) {
    try { & $Operation } catch { return }
    throw 'Unsafe command accepted'
}
if (Get-LegacyInstallHash $bin $new '') { throw 'Fresh install' }
Copy-Item "$env:LOCALAPPDATA\legacy.bin" $exe
$old = Get-FileSha256 $exe
Expect-Rejection { Get-LegacyInstallHash $bin $new '' }
Expect-Rejection { Get-LegacyInstallHash $bin $new $old }
Set-Content $alias 'different'
Expect-Rejection { Get-LegacyInstallHash $bin $new '' }
Expect-Rejection { Get-LegacyInstallHash $bin (Get-FileSha256 $alias) $old }
Copy-Item -LiteralPath $exe -Destination $alias -Force
if ((Get-LegacyInstallHash $bin $new '') -ne $old) { throw 'Expected legacy copies' }
if (Get-LegacyInstallHash $bin $old '') { throw 'Same payload' }
if (Get-LegacyInstallHash $bin $new $old) { throw 'Managed upgrade' }
Expect-Rejection { Get-LegacyInstallHash $bin $new ('B' * 64) }
Set-Content $exe -Encoding Ascii 'MZ test PYAPP chrys-runtime.exe'
Copy-Item -LiteralPath $exe -Destination $alias -Force
Expect-Rejection { Get-LegacyInstallHash $bin $new '' }
Copy-Item "$env:LOCALAPPDATA\legacy.bin" $exe -Force
[IO.File]::Delete($alias)
$null = New-Item -ItemType HardLink -Path $alias -Target $exe
if ((Get-LegacyInstallHash $bin $new '') -ne $old) { throw 'Expected legacy links' }
$null = New-Item -ItemType HardLink -Path "$bin\external.exe" -Target $exe
Expect-Rejection { Get-LegacyInstallHash $bin $new '' }
""",
    )


def test_legacy_confirmation_flow(tmp_path: Path) -> None:
    # Redirect shell locations only. Run the actual verifier against a disposable offline CLI.
    verifier = VERIFY.replace("[Environment]::GetFolderPath('Programs')", r'"$env:LOCALAPPDATA\menu"')
    verifier = verifier.replace(
        "[Environment]::GetEnvironmentVariable('Path','User')", r'"$env:LOCALAPPDATA\chrys\bin"'
    )
    verifier = verifier.replace("[Environment]::GetEnvironmentVariable('Path','Machine')", "''")
    assert "GetFolderPath('Programs')" not in verifier and "GetEnvironmentVariable('Path'" not in verifier
    (tmp_path / "verify.ps1").write_text(verifier, encoding="utf-8-sig")
    (tmp_path / "maintenance.ps1").write_bytes((SCRIPTS / "maintenance.ps1").read_bytes())
    exercise_windows_helper(
        tmp_path,
        r"""
$base = $env:LOCALAPPDATA
$bin = "$base\chrys\bin"
$root = "$base\pyapp\data\chrys\17758\0.38.0"
$null = New-Item -ItemType Directory -Path $bin,"$base\menu","$root\python"
$null = New-Item -ItemType File -Path "$base\pyapp\cache\locks\installation-chrys-17758-0.38.0" -Force
Add-Type -OutputAssembly "$base\payload.exe" -OutputType ConsoleApplication -TypeDefinition @'
using System;
using System.IO;
public class Fixture {
    public static int Main(string[] args) {
        if (args[0] == "--version") { Console.WriteLine("0.38.0"); return 0; }
        if (args[0] != "install") return 2;
        var home = Environment.GetEnvironmentVariable("LOCALAPPDATA");
        File.AppendAllText(Path.Combine(home, "attempts"), "I");
        var py = Path.Combine(home, @"pyapp\data\chrys\17758\0.38.0\python");
        if (Directory.Exists(py)) {
            Console.OutputEncoding = new System.Text.UTF8Encoding(false);
            Console.Error.WriteLine("Error: unable to create Chrys runtime alias " + py +
                @"\chrys-runtime.exe from " + py + @"\python.exe (os error 2)");
            return 1;
        }
        foreach (var name in new[]{"chrys.exe", "aixcoding-cli.exe"})
            File.Copy(Path.Combine(home, "payload.exe"), Path.Combine(home, @"chrys\bin", name), true);
        return 0;
    }
}
'@
function Invoke-Verification([int]$Expected) {
    & "$PSHOME\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$base\verify.ps1" -Payload "$base\payload.exe" -ExpectedVersion 0.38.0 -ErrorFile "$base\reason" -LogFile "$base\log" @args
    if ($LASTEXITCODE -ne $Expected) { throw "Expected $Expected got $LASTEXITCODE. $(Get-Content $base\log)" }
}
foreach ($name in 'chrys.exe','aixcoding-cli.exe') { Copy-Item "$base\legacy.bin" "$bin\$name" }
Invoke-Verification 43
if ((Get-Content "$base\reason.legacy") -ne (Get-FileSha256 "$base\legacy.bin")) { throw 'Wrong candidate' }
foreach ($name in 'chrys.exe','aixcoding-cli.exe') { Add-Content "$bin\$name" 'changed' }
Invoke-Verification 1 -ConfirmLegacy
if ((Test-Path "$base\attempts") -or !(Test-Path $root)) { throw 'Unapproved install' }
foreach ($name in 'chrys.exe','aixcoding-cli.exe') { Copy-Item "$base\legacy.bin" "$bin\$name" -Force }
Invoke-Verification 42 -ConfirmLegacy
if (!(Test-Path $root) -or (Get-Content "$base\attempts") -ne 'I') { throw 'Unexpected repair' }
Invoke-Verification 0 -ConfirmLegacy -Repair
$record = Get-Content "$base\reason.json" -Raw | ConvertFrom-Json
if ($record.pathAdded -or $record.hash -ne (Get-FileSha256 "$base\payload.exe") -or
    (Test-Path $root) -or (Get-Content "$base\attempts") -ne 'II' -or
    !(Test-Path "$base\menu\aixcoding-cli.lnk")) { throw 'Invalid retry or ownership' }
""",
    )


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
$badRoot = $root.Replace('17758','notnumeric')
$null = New-Item -ItemType Directory -Path "$badRoot\python"
$null = New-Item -ItemType File -Path $lock.Replace('17758','notnumeric')
if (Get-RepairId $msg.Replace('17758','notnumeric') '0.38.0') { throw 'Non-numeric ID' }
try { Move-BrokenRuntime 'notnumeric' '0.38.0' } catch { $invalid = $true }
if (!$invalid -or !(Test-Path $badRoot)) { throw 'Moved non-numeric folder' }
$junction = $root.Replace('17758','17759')
$null = New-Item -ItemType Directory -Path (Split-Path $junction)
$null = New-Item -ItemType Junction -Path $junction -Target $badRoot
try { Get-RepairId $msg.Replace('17758','17759') '0.38.0' } catch { $redirected = $true }
if (!$redirected) { throw 'Accepted directory junction' }
""",
    )


def test_repair_releases_runtime_probes_before_moving(tmp_path: Path) -> None:
    exercise_windows_helper(
        tmp_path,
        r"""
$base = "$env:LOCALAPPDATA\pyapp"
$root = "$base\data\chrys\17758\0.38.0"
$py = "$root\python"
$null = New-Item -ItemType File -Path "$base\cache\locks\installation-chrys-17758-0.38.0" -Force
foreach ($layout in 'hardlink','copy') {
    $null = New-Item -ItemType Directory -Path $py
    Set-Content "$py\pythonw.exe" 'runtime'
    Set-Content "$py\python314.dll" 'library'
    if ($layout -eq 'hardlink') {
        $null = New-Item -ItemType HardLink -Path "$py\chrys-runtimew.exe" -Target "$py\pythonw.exe"
    } else {
        Copy-Item -LiteralPath "$py\pythonw.exe" -Destination "$py\chrys-runtimew.exe"
    }
    $held = [IO.File]::Open("$py\python314.dll", 'Open', 'Read', 'Read')
    $blocked = $false
    try {
        try { Move-BrokenRuntime '17758' '0.38.0' } catch [IO.IOException] {
            $blocked = $_.Exception.GetBaseException().Message.Contains('python314.dll')
            if (!$blocked) { throw }
        }
        if (!$blocked -or !(Test-Path "$py\pythonw.exe")) { throw "Moved occupied $layout runtime" }
    } finally { $held.Dispose() }
    $backup = Move-BrokenRuntime '17758' '0.38.0'
    if ((Test-Path $root) -or (Get-Content "$backup\python\pythonw.exe") -ne 'runtime' -or
        (Get-Content "$backup\python\chrys-runtimew.exe") -ne 'runtime' -or
        (Get-Content "$backup\python\python314.dll") -ne 'library') { throw "Incomplete $layout backup" }
}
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
Set-Content "$bin\chrys.exe" 'replacement'
Set-Content "$bin\aixcoding-cli.exe" 'owned'
$held = [IO.File]::Open("$bin\chrys.exe", 'Open', 'Read', 'Read')
try { Remove-OwnedCommands $bin $hash } finally { $held.Dispose() }
if ((Get-Content "$bin\chrys.exe") -ne 'replacement' -or (Test-Path "$bin\aixcoding-cli.exe")) {
    throw 'Modified command must not be probed for writing or deleted'
}
Set-Content "$bin\chrys.exe" 'owned'
Set-Content "$bin\aixcoding-cli.exe" 'owned'
foreach ($name in 'chrys.exe','aixcoding-cli.exe') {
    $held = [IO.File]::Open("$bin\$name", 'Open', 'Read', 'Read')
    $blocked = $false
    try { Remove-OwnedCommands $bin $hash } catch { $blocked = $true } finally { $held.Dispose() }
    if (!$blocked -or !(Test-Path "$bin\chrys.exe") -or !(Test-Path "$bin\aixcoding-cli.exe")) {
        throw 'Partial deletion of an in-use install'
    }
}
# Replace a command between verification and removal to exercise the second hash check.
function Get-FileSha256([string]$Path) {
    if ($Path -eq "$bin\chrys.exe" -and ++$script:reads -eq 2) { Set-Content $Path 'changed' }
    if ((Get-Content $Path) -eq 'owned') { return $hash }
    return 'different'
}
$script:reads = 0
Remove-OwnedCommands $bin $hash
if ((Get-Content "$bin\chrys.exe") -ne 'changed') { throw 'Removed changed command' }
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
