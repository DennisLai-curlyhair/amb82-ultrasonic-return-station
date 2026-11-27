$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$bin=Join-Path $PSScriptRoot 'bin';New-Item -ItemType Directory -Force $bin|Out-Null
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat'
if(-not(Test-Path -LiteralPath $vs)){throw '需要 VS 2022 C++ Build Tools，或以 g++ -std=c++11 -I firmware/ReturnStation tests/core_test.cpp 編譯執行。'}
$lines=@('@echo off',('call "'+$vs+'" >nul'),'cl /nologo /EHsc /std:c++14 /I "..\firmware\ReturnStation" /Fo:bin\core.obj /Fe:bin\core.exe core_test.cpp','if errorlevel 1 exit /b 1','bin\core.exe','exit /b %errorlevel%')
[IO.File]::WriteAllLines((Join-Path $bin 'run.cmd'),$lines,[Text.Encoding]::Default)
Push-Location $PSScriptRoot
try{& cmd.exe /d /c bin\run.cmd}finally{Pop-Location}
if($LASTEXITCODE){throw 'Core tests failed'}
