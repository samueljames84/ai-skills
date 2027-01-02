@echo off
rem fixit: <purpose>
setlocal
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmm"') do set "D=%%d"
set "LOG=%~dp0%~n0_%D%.log"
set "TMPF=%TEMP%\%~n0.tmp"
call :main > "%TMPF%" 2>&1
powershell -NoProfile -Command "(Get-Content $env:TMPF) -replace '(?i)((password|passwd|token|secret|api[_-]?key)\s*[=:]\s*)\S+','$1****' | ForEach-Object { $_; Add-Content -Path $env:LOG -Value $_ }"
del "%TMPF%"
echo Log: %LOG%
pause
exit /b

:main
echo ===== %~n0 %date% %time% %COMPUTERNAME% =====
ver
rem add checks or actions here; report each as OK or FAIL
echo RESULT: see checks above
exit /b
