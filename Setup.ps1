param([string]$PythonPath='')
$ErrorActionPreference='Stop'
if(-not $PythonPath){$candidate=Join-Path $env:USERPROFILE 'anaconda3\python.exe';if(Test-Path -LiteralPath $candidate){$PythonPath=$candidate}else{$PythonPath=(Get-Command python -ErrorAction Stop).Source}}
& $PythonPath -m venv (Join-Path $PSScriptRoot '.venv')
if($LASTEXITCODE){throw '建立 Python 環境失敗，請安裝 Python 3.10+ 並用 -PythonPath 指定。'}
& (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if($LASTEXITCODE){throw '安裝 pyserial 失敗'}
Write-Host '環境完成。執行 Start.ps1 即可開啟 localhost:8090。'
