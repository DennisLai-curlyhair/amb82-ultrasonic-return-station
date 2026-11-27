param([string]$SerialPort='auto',[int]$WebPort=8090,[switch]$Offline,[switch]$NoBrowser)
$ErrorActionPreference='Stop'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath $python)){throw '請先執行 Setup.ps1'}
$lock=$null
try{
 $lock=[IO.File]::Open((Join-Path $PSScriptRoot '.instance-lock'),'OpenOrCreate','ReadWrite','None')
 $argsList=@((Join-Path $PSScriptRoot 'app\server.py'),'--serial',$SerialPort,'--port',"$WebPort")
 if($Offline){$argsList+='--offline'};if($NoBrowser){$argsList+='--no-browser'}
 & $python @argsList
 if($LASTEXITCODE){throw '服務未成功啟動，請查看上方錯誤（例如連接埠被占用）'}
}finally{if($lock){$lock.Dispose()}}
