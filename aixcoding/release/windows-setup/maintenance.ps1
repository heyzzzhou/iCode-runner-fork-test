# Shared by the installer and the standalone per-user uninstaller.
param([switch]$Uninstall, [string]$UninstallError)
$ErrorActionPreference = 'Stop'

function Get-FileSha256([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
        finally { $sha.Dispose() }
    } finally { $stream.Dispose() }
}

function Protect-SetupText([string]$Text) {
    $Text = $Text -replace '(?im)^\s*-\s*PID\s+(\d+):.*$', 'PID $1 [command omitted]'
    $Text = $Text -replace '(?i)(authorization|bearer|token|password|secret|api[_-]?key)\b["'']?[\s:=]+[^\r\n]+', '$1 [redacted]'
    return ($Text -replace '(?i)(https?://)[^/\s@]+@', '$1[redacted]@').Trim()
}

function Write-SetupLog([string]$File, [string]$Text) {
    try {
        [IO.File]::AppendAllText($File, "$(Get-Date -Format o) $(Protect-SetupText $Text)" + [Environment]::NewLine)
    } catch {
        $script:LogFailed = $true
    }
}

function Assert-LocalPath([string]$Path, [string]$BasePath = $env:LOCALAPPDATA) {
    $base = [IO.Path]::GetFullPath($BasePath).TrimEnd('\')
    $full = [IO.Path]::GetFullPath($Path)
    if (!$full.StartsWith("$base\", [StringComparison]::OrdinalIgnoreCase)) { throw "Unexpected path: $Path" }
    $item = [IO.Path]::GetPathRoot($full)
    foreach ($part in $full.Substring($item.Length).Split('\')) {
        $item = Join-Path $item $part
        try { $attributes = [IO.File]::GetAttributes($item) }
        catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException] { return }
        if ($attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Redirected path: $item" }
    }
}

function Get-RepairId([string]$Message, [string]$Version) {
    if ($env:PYAPP_INSTALL_DIR_CHRYS) { return }
    $prefix = [regex]::Escape("$env:LOCALAPPDATA\pyapp\data\chrys\")
    $pattern = 'unable to create Chrys runtime alias (' + $prefix + '([0-9]+)\\' +
        [regex]::Escape($Version) + '\\python\\)chrys-runtime\.exe from \1python\.exe' +
        '\s+(?:Caused by:\s+[^\r\n(]*)?\(os error 2\)\s*\z'
    if ($Message -match $pattern) {
        $id = $Matches[2]
        $folder = "$env:LOCALAPPDATA\pyapp\data\chrys\$id\$Version"
        Assert-LocalPath "$folder\python\python.exe"
        if ((Test-Path -LiteralPath $folder -PathType Container) -and
            !(Test-Path -LiteralPath "$folder\python\python.exe")) { return $id }
    }
}

function Move-BrokenRuntime([string]$Id, [string]$Version) {
    if ($env:PYAPP_INSTALL_DIR_CHRYS -or $Id -notmatch '^[0-9]+\z' -or $Version -notmatch '^\d+\.\d+\.\d+\z') {
        throw 'Unexpected PyApp layout.'
    }
    $base = "$env:LOCALAPPDATA\pyapp"
    $root = "$base\data\chrys\$Id\$Version"
    $lock = "$base\cache\locks\installation-chrys-$Id-$Version"
    $backups = "$env:LOCALAPPDATA\chrys\repair-backups"
    Assert-LocalPath $lock
    Assert-LocalPath $backups
    # Open the existing PyApp lock exclusively. Refuse unknown layouts and concurrent extraction.
    $guard = [IO.File]::Open($lock, 'Open', 'ReadWrite', 'None')
    $handles = @()
    try {
        Assert-LocalPath "$root\python\python.exe"
        if (!(Test-Path -LiteralPath $root -PathType Container) -or (Test-Path -LiteralPath "$root\python\python.exe")) {
            throw 'Runtime changed. Retry installation.'
        }
        foreach ($name in 'chrys-runtime.exe','chrys-runtimew.exe','pythonw.exe','python3.dll','python314.dll') {
            $file = "$root\python\$name"
            Assert-LocalPath $file
            if (Test-Path -LiteralPath $file) {
                $handles += [IO.File]::Open($file, 'Open', 'ReadWrite', 'Delete')
            }
        }
        $null = [IO.Directory]::CreateDirectory($backups)
        $backup = Join-Path $backups ([guid]::NewGuid().ToString('N'))
        [IO.Directory]::Move($root, $backup)
        return $backup
    } finally {
        foreach ($handle in $handles) { $handle.Dispose() }
        $guard.Dispose()
    }
}

function Remove-PathEntry([string]$Value, [string]$Bin) {
    $parts = $Value.Split(';')
    $entries = @($parts | Where-Object { $_.Trim('"').TrimEnd('\') -ne $Bin })
    if ($parts.Count - $entries.Count -eq 1) { return $entries -join ';' }
    return $Value
}

function Remove-OwnedCommands([string]$Bin, [string]$Hash) {
    $owned = @()
    foreach ($name in 'aixcoding-cli.exe','chrys.exe') {
        $file = Join-Path $Bin $name
        Assert-LocalPath $file
        if ((Test-Path -LiteralPath $file -PathType Leaf) -and (Get-FileSha256 $file) -eq $Hash) {
            # Probe both names before unlinking either one. They can point at the same file.
            [IO.File]::Open($file, 'Open', 'ReadWrite', 'None').Dispose()
            $owned += $file
        }
    }
    foreach ($file in $owned) {
        Assert-LocalPath $file
        if ((Get-FileSha256 $file) -eq $Hash) { [IO.File]::Delete($file) }
    }
}

if ($Uninstall) {
    try {
        $bin = "$env:LOCALAPPDATA\chrys\bin"
        $manifest = "$env:LOCALAPPDATA\chrys\setup\ownership.json"
        Assert-LocalPath $manifest
        $state = [IO.File]::ReadAllText($manifest) | ConvertFrom-Json
        if ($state.hash -isnot [string] -or $state.hash -notmatch '^[0-9a-f]{64}\z' -or
            $state.pathAdded -isnot [bool] -or $state.shortcut -isnot [string] -or
            $state.shortcut -notmatch '^[0-9a-f]{64}\z') { throw 'Invalid Setup ownership record.' }
        $menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'aixcoding-cli.lnk'
        Assert-LocalPath $menu ([Environment]::GetFolderPath('Programs'))
        Remove-OwnedCommands $bin $state.hash
        if ((Test-Path -LiteralPath $menu) -and (Get-FileSha256 $menu) -eq $state.shortcut) {
            $link = (New-Object -ComObject WScript.Shell).CreateShortcut($menu)
            if ($link.TargetPath -eq "$bin\aixcoding-cli.exe") { [IO.File]::Delete($menu) }
        }
        if ($state.pathAdded -and (!(Test-Path -LiteralPath $bin) -or !(Get-ChildItem -LiteralPath $bin -Force))) {
            $old = [Environment]::GetEnvironmentVariable('Path', 'User')
            $new = Remove-PathEntry $old $bin
            if ($old -ne $new) { [Environment]::SetEnvironmentVariable('Path', $new, 'User') }
        }
        [IO.File]::Delete($manifest)
    } catch {
        [IO.File]::WriteAllText($UninstallError, $_.Exception.Message)
        exit 1
    }
}
