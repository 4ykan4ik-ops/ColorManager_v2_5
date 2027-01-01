@echo off
setlocal
cd /d "%~dp0"
if exist "KOMPAS_Assembly_Color_Manager.exe" (
  start "" "%~dp0KOMPAS_Assembly_Color_Manager.exe"
  exit /b 0
)
if exist "release\KOMPAS_Assembly_Color_Manager_v2.5_Portable\KOMPAS_Assembly_Color_Manager.exe" (
  start "" "%~dp0release\KOMPAS_Assembly_Color_Manager_v2.5_Portable\KOMPAS_Assembly_Color_Manager.exe"
  exit /b 0
)
echo This is the source build kit, not a compiled portable application.
echo Build on an approved Windows PC using Build_Portable.bat.
echo No downloads or installations were performed by this launcher.
pause
exit /b 1
