param(
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][string]$ExpectedVersion,
    [Parameter(Mandatory)][string]$ErrorFile,
    [Parameter(Mandatory)][string]$LogFile,
    [switch]$ConfirmLegacy,
    [switch]$Repair
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\maintenance.ps1"

function Invoke-OfflineCommand([string]$Exe, [string]$Argument) {
    $process = New-Object Diagnostics.Process
    try {
        $info = $process.StartInfo
        $info.FileName = $Exe
        $info.Arguments = $Argument
        $info.UseShellExecute = $false
        $info.RedirectStandardInput = $info.RedirectStandardOutput = $info.RedirectStandardError = $true
        $info.StandardOutputEncoding = $info.StandardErrorEncoding = [Text.Encoding]::UTF8
        $info.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
        $null = $process.Start()
        $process.StandardInput.Close()
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        $out = $stdout.Result.Trim()
        $err = $stderr.Result.Trim()
        Write-SetupLog $LogFile "$stage exit=$($process.ExitCode) stdout: $out"
        Write-SetupLog $LogFile "$stage stderr: $err"
        if ($process.ExitCode -ne 0) {
            $detail = "$err $out".Trim()
            if ($Argument -eq 'install' -and !$Repair) {
                $id = Get-RepairId $err $productVersion
                if ($id) {
                    [IO.File]::WriteAllText("$ErrorFile.id", $id)
                    $script:failureCode = 42
                }
            }
            throw "Command failed ($($process.ExitCode)). $detail"
        }
        return $out
    } finally { $process.Dispose() }
}

$stage = 'preflight'
$failureCode = 1
$productVersion = $ExpectedVersion -replace '-dev-[0-9a-f]+$',''
try {
    $bin = Join-Path $env:LOCALAPPDATA 'chrys\bin'
    $installed = Join-Path $bin 'aixcoding-cli.exe'
    $manifest = "$env:LOCALAPPDATA\chrys\setup\ownership.json"
    Assert-LocalPath $manifest
    Assert-LocalPath "$env:LOCALAPPDATA\chrys\setup\maintenance.ps1"
    Assert-LocalPath $installed
    Assert-LocalPath "$bin\chrys.exe"
    $before = [Environment]::GetEnvironmentVariable('Path','User') -split ';' |
        ForEach-Object { $_.Trim('"').TrimEnd('\') }
    $pathAdded = $before -notcontains $bin
    $hash = Get-FileSha256 $Payload
    $pending = "$env:LOCALAPPDATA\chrys\setup\pending-path"
    Assert-LocalPath $pending
    $managedHash = ''
    if (Test-Path -LiteralPath $manifest) {
        $previous = [IO.File]::ReadAllText($manifest) | ConvertFrom-Json
        if ($previous.hash -isnot [string] -or $previous.hash -notmatch '^[0-9a-f]{64}\z' -or
            $previous.pathAdded -isnot [bool]) { throw 'Invalid Setup ownership record. Contact support.' }
        $managedHash = $previous.hash
        $pathAdded = $pathAdded -or ($previous.pathAdded -is [bool] -and $previous.pathAdded)
    }
    $legacy = Get-LegacyInstallHash $bin $hash $managedHash
    if ((Test-Path -LiteralPath $pending) -and (Test-Path -LiteralPath $installed) -and
        [IO.File]::ReadAllText($pending) -eq $hash -and (Get-FileSha256 $installed) -eq $hash) {
        $pathAdded = $true
    }
    $programs = [Environment]::GetFolderPath('Programs')
    $path = Join-Path $programs 'aixcoding-cli.lnk'
    Assert-LocalPath $path $programs
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($path)
    if ((Test-Path -LiteralPath $path) -and $shortcut.TargetPath -ne $installed) {
        throw "Start menu shortcut already belongs to another application: $path"
    }
    if ($ConfirmLegacy) {
        if (!$legacy -or $legacy -ne [IO.File]::ReadAllText("$ErrorFile.legacy")) {
            throw 'Existing commands changed since confirmation. Restart Setup.'
        }
    } elseif ($legacy) {
        [IO.File]::WriteAllText("$ErrorFile.legacy", $legacy)
        $script:failureCode = 43
        throw 'An older CLI requires confirmation. Run Setup interactively to replace it.'
    }

    if ($Repair) {
        $stage = 'repair'
        $id = [IO.File]::ReadAllText("$ErrorFile.id")
        $backup = Move-BrokenRuntime $id $productVersion
        Write-SetupLog $LogFile "repair backup: $backup"
        $stage = 'retry'
    } else { $stage = 'install' }
    $null = Invoke-OfflineCommand $Payload 'install'
    $stage = 'verify'
    $userPath = [Environment]::GetEnvironmentVariable('Path','User')
    $dirs = $userPath -split ';' | ForEach-Object { $_.Trim('"').TrimEnd('\') }
    if ($dirs -notcontains $bin) { throw "User PATH is missing $bin" }
    if ($before -notcontains $bin) {
        $null = [IO.Directory]::CreateDirectory((Split-Path $pending))
        if (Test-Path -LiteralPath $pending) { [IO.File]::Delete($pending) }
        [IO.File]::WriteAllText($pending, $hash)
    }
    if ($hash -ne (Get-FileSha256 $installed) -or $hash -ne (Get-FileSha256 "$bin\chrys.exe")) {
        throw "Installed command differs from the package: $installed"
    }
    $version = Invoke-OfflineCommand $installed '--version'
    if ($version -ne $productVersion) { throw "Unexpected installed version: $version" }
    $env:Path = [Environment]::ExpandEnvironmentVariables(([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + $userPath))
    $resolved = (Get-Command aixcoding-cli -CommandType Application | Select-Object -First 1).Source
    if ($resolved -ne $installed) { throw "Another command takes precedence: $resolved" }
    $stage = 'shortcut'
    $shortcut.TargetPath = $installed
    $shortcut.Arguments = ''
    $shortcut.WorkingDirectory = [Environment]::GetFolderPath('UserProfile')
    $shortcut.Save()
    if ($shell.CreateShortcut($path).TargetPath -ne $installed) { throw "Could not save shortcut: $path" }
    $stage = 'ownership'
    $record = @{ hash=$hash; pathAdded=$pathAdded; shortcut=(Get-FileSha256 $path) }
    [IO.File]::WriteAllText("$ErrorFile.json", ($record | ConvertTo-Json -Compress))
    Write-SetupLog $LogFile 'verification successful'
} catch {
    $reason = Protect-SetupText "$stage failed: $($_.Exception.Message)"
    if ($backup) { $reason += " Backup: $backup" }
    Write-SetupLog $LogFile $reason
    if ($LogFailed) { $reason += ' Could not write setup log.' }
    [IO.File]::WriteAllText($ErrorFile, $reason)
    exit $failureCode
}
