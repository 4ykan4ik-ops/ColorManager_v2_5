@echo off
setlocal
cd /d "%~dp0"
if not exist "KOMPAS_Assembly_Color_Manager.exe" goto fail
set "REPORT=%TEMP%\STK_Color_Manager_Check_%RANDOM%_%RANDOM%.json"
start "" /wait "%~dp0KOMPAS_Assembly_Color_Manager.exe" --self-test "%REPORT%"
set "RC=%ERRORLEVEL%"
if not exist "%REPORT%" goto fail
type "%REPORT%"
echo.
echo Report: %REPORT%
echo This check does not connect to KOMPAS or change model files.
pause
exit /b %RC%
:fail
echo Check failed: executable or report missing. Contact IT.
pause
exit /b 1
