[Setup]
AppId=AIxCoding.CLI.User
AppName=AIxCoding CLI
AppVersion={#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed={#SystemArch}
DefaultDirName={localappdata}\chrys\setup
DisableDirPage=yes
UsePreviousAppDir=no
Uninstallable=yes
UninstallDisplayName=AIxCoding CLI
CreateUninstallRegKey=yes
CloseApplications=no
ChangesEnvironment=yes
OutputBaseFilename=aixcoding-cli-windows-{#Arch}-v{#Version}-setup
Compression=none
SetupMutex=AIxCodingWindowsSetup
SetupLogging=yes

[Files]
Source: "{#Payload}"; DestName: "aixcoding-cli.exe"; Flags: dontcopy
Source: "verify-install.ps1"; Flags: dontcopy

Source: "maintenance.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "{tmp}\setup-error.txt.json"; DestDir: "{app}"; DestName: "ownership.json"; ExternalSize: 512; Flags: external ignoreversion

[Code]
var
  SetupLog, Stage: String;
  LogFailed, Registered, RepairAttempted: Boolean;

function FileAttrs(Name: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function SafeLocation(Path: String): Boolean;
var
  Attr: LongWord;
begin
  Result := False;
  while Length(Path) > 3 do
  begin
    Attr := FileAttrs(Path);
    if (Attr <> $FFFFFFFF) and ((Attr and $400) <> 0) then Exit;
    Path := ExtractFileDir(Path);
  end;
  Result := True;
end;

function AcquireMaintenance(): Boolean;
begin
  Result := not CheckForMutexes('AIxCodingCLIMaintenance');
  if Result then CreateMutex('AIxCodingCLIMaintenance')
  else SuppressibleMsgBox('AIxCoding CLI maintenance is already running.', mbError, MB_OK, IDOK);
end;

function InitializeUninstall(): Boolean;
begin
  Result := AcquireMaintenance() and SafeLocation(ExpandConstant('{app}\maintenance.ps1'));
end;

procedure RecordEvent(Text: String);
begin
  if not SaveStringToFile(SetupLog, UTF8Encode(GetDateTimeString('yyyy-mm-dd hh:nn:ss', '-', ':') +
      ' {#Version} {#Arch} ' + Text + #13#10), True) then LogFailed := True;
end;

function InitializeSetup(): Boolean;
var
  Folder: String;
begin
  Result := False;
  if not AcquireMaintenance() then Exit;
  Folder := ExpandConstant('{localappdata}\chrys\logs');
  if not SafeLocation(Folder) then
  begin
    SuppressibleMsgBox('Redirected setup log folder: ' + Folder, mbError, MB_OK, IDOK);
    Exit;
  end;
  SetupLog := Folder + '\setup-' + GetDateTimeString('yyyymmdd-hhnnss', '-', ':') +
    '-' + ExtractFileName(ExpandConstant('{tmp}')) + '.log';
  LogFailed := not ForceDirectories(Folder);
  RecordEvent('starting');
  Result := True;
end;

function PowerShell(Script, Params: String): Integer;
var
  Code: Integer;
begin
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + Script + '" ' + Params,
    ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, Code) then
    RaiseException(Format('PowerShell startup failed (%d): %s', [Code, SysErrorMessage(Code)]));
  Result := Code;
end;

function ReadDetail(Path: String): String;
var
  Detail: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(Path, Detail) then Result := UTF8Decode(Detail);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Verifier, Params, MessageFile: String;
  Code: Integer;
begin
  Result := '';
  try
    Stage := 'preflight';
    if CompareText(ExpandConstant('{app}'), ExpandConstant('{localappdata}\chrys\setup')) <> 0 then
      RaiseException('This package requires the per-user AIxCoding CLI directory.');
    Stage := 'extract';
    ExtractTemporaryFile('aixcoding-cli.exe');
    ExtractTemporaryFile('maintenance.ps1');
    ExtractTemporaryFile('verify-install.ps1');
    Verifier := ExpandConstant('{tmp}\verify-install.ps1');
    MessageFile := ExpandConstant('{tmp}\setup-error.txt');
    Params := '-Payload "' + ExpandConstant('{tmp}\aixcoding-cli.exe') +
      '" -ExpectedVersion "{#Version}" -ErrorFile "' + MessageFile + '" -LogFile "' + SetupLog + '"';
    Stage := 'install';
    DeleteFile(MessageFile);
    Code := PowerShell(Verifier, Params);
    if (Code = 43) and not WizardSilent then
    begin
      if MsgBox('An earlier AIxCoding CLI installation was detected in ' +
          ExpandConstant('{localappdata}\chrys\bin') + '.' + #13#10 +
          'Replace the existing CLI commands and register Windows uninstall? Your settings and sessions will be kept.',
          mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES then
        RaiseException('Replacement cancelled. Existing CLI commands were kept.');
      RecordEvent('existing CLI replacement approved');
      Params := Params + ' -ConfirmLegacy';
      DeleteFile(MessageFile);
      Code := PowerShell(Verifier, Params);
    end;
    if (Code = 42) and not WizardSilent and not RepairAttempted then
    begin
      if MsgBox('The local PyApp runtime is missing python.exe.' + #13#10 +
          'Back up the damaged runtime and retry installation once offline?',
          mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        RepairAttempted := True;
        Stage := 'repair';
        RecordEvent('repair approved');
        DeleteFile(MessageFile);
        Code := PowerShell(Verifier, Params + ' -Repair');
      end
      else RecordEvent('repair declined');
    end;
    if Code <> 0 then
      RaiseException(Format('Setup helper failed (%d). ', [Code]) + ReadDetail(MessageFile));
    if not FileExists(MessageFile + '.json') then RaiseException('Missing CLI ownership record.');
    Stage := 'uninstall registration';
    RecordEvent(Stage);
  except
    Result := Stage + ': ' + GetExceptionMessage;
    RecordEvent(Result);
    if LogFailed then Result := Result + #13#10 + 'Could not write setup log.'
    else Result := Result + #13#10 + 'Log: ' + SetupLog;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    Registered := True;
    DeleteFile(ExpandConstant('{app}\pending-path'));
    RecordEvent('installation completed');
  end;
end;

procedure DeinitializeSetup();
begin
  if (not Registered) and (Stage = 'uninstall registration') then
    RecordEvent('Setup stopped before completing uninstall registration. Inno log: ' + ExpandConstant('{log}'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  MessageFile: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    MessageFile := ExpandConstant('{tmp}\uninstall-error.txt');
    try
      if PowerShell(ExpandConstant('{app}\maintenance.ps1'),
          '-Uninstall -UninstallError "' + MessageFile + '"') <> 0 then
        RaiseException('Could not remove AIxCoding CLI. ' + ReadDetail(MessageFile));
    except
      SuppressibleMsgBox(GetExceptionMessage, mbError, MB_OK, IDOK);
      Abort;
    end;
  end;
end;
