param([switch]$Upload,[string]$SerialPort='', [string]$ToolsRoot='')
$ErrorActionPreference='Stop'
if(-not $ToolsRoot){$ToolsRoot=@((Join-Path $PSScriptRoot '.tools'),(Join-Path (Split-Path $PSScriptRoot -Parent) '物聯網作業一\.tools'))|Where-Object {Test-Path -LiteralPath (Join-Path $_ 'cli\arduino-cli.exe')}|Select-Object -First 1}
if(-not $ToolsRoot){throw '請先安裝 Arduino CLI 與 Realtek AmebaPro2 SDK 4.1.0，或使用 -ToolsRoot 指定工具目錄。詳見 README.md'}
if($Upload -and -not $SerialPort){throw '燒錄請明確指定 -SerialPort COMx，並先進入 BOOT 模式。'}
$ToolsRoot=(Resolve-Path -LiteralPath $ToolsRoot).Path
$free=@('P','Q','R','S','T','U','V')|Where-Object {-not(Test-Path "${_}:\")}
if($free.Count -lt 2){throw '需要兩個空閒磁碟代號處理中文路徑'}
$pl=$free[0];$tl=$free[1]
$oldData=$env:ARDUINO_DIRECTORIES_DATA;$oldProfile=$env:USERPROFILE;$oldLang=$env:LANG;$oldLocale=$env:LC_ALL
$profile=Join-Path $ToolsRoot 'ameba-cli-profile';$local=Join-Path $profile 'AppData\Local'
New-Item -ItemType Directory -Force $local | Out-Null
if(-not(Test-Path -LiteralPath (Join-Path $local 'Arduino15'))){New-Item -ItemType Junction -Path (Join-Path $local 'Arduino15') -Target (Join-Path $ToolsRoot 'arduino-data')|Out-Null}
subst.exe "${pl}:" $PSScriptRoot
if($LASTEXITCODE){throw 'Project drive mapping failed'}
try{
 subst.exe "${tl}:" $ToolsRoot
 if($LASTEXITCODE){throw 'Tools drive mapping failed'}
 $env:ARDUINO_DIRECTORIES_DATA="${tl}:\arduino-data";$env:USERPROFILE="${tl}:\ameba-cli-profile";$env:LANG='C';$env:LC_ALL='C'
 New-Item -ItemType Directory -Force "$PSScriptRoot\.build","$PSScriptRoot\build"|Out-Null
 $cfg=@{directories=@{data="${tl}:\arduino-data";downloads="${tl}:\downloads";user="${pl}:\.build\sketchbook"}}
 [IO.File]::WriteAllText("${pl}:\.build\cli.json",($cfg|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
 $cli="${tl}:\cli\arduino-cli.exe"
 & $cli compile --config-file "${pl}:\.build\cli.json" --fqbn 'realtek:AmebaPro2:Ameba_AMB82-MINI:04_CameraOption=f37' --build-path "${pl}:\build" "${pl}:\firmware\ReturnStation"
 if($LASTEXITCODE){throw 'Firmware build failed'}
 if($Upload){
  & $cli upload --config-file "${pl}:\.build\cli.json" --fqbn 'realtek:AmebaPro2:Ameba_AMB82-MINI:04_CameraOption=f37' --port $SerialPort --input-dir "${pl}:\build" "${pl}:\firmware\ReturnStation" 2>&1 | Tee-Object -Variable result
  if($LASTEXITCODE -or ($result -join "`n") -notmatch 'upload success'){throw '未確認燒錄成功；請檢查 COM、BOOT 模式與完整輸出'}
 }
 Get-FileHash -LiteralPath "$PSScriptRoot\build\flash_ntz.bin" -Algorithm SHA256
}finally{$env:ARDUINO_DIRECTORIES_DATA=$oldData;$env:USERPROFILE=$oldProfile;$env:LANG=$oldLang;$env:LC_ALL=$oldLocale;subst.exe "${tl}:" /D;subst.exe "${pl}:" /D}
