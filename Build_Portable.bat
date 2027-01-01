@echo off
setlocal
cd /d "%~dp0"
if /i not "%OS%"=="Windows_NT" goto fail
if exist ".build_venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto pythonpath
py -3.13 -m venv .build_venv
if not errorlevel 1 goto deps
py -3.12 -m venv .build_venv
if not errorlevel 1 goto deps
:pythonpath
python -m venv .build_venv
if errorlevel 1 goto fail
:deps
".build_venv\Scripts\python.exe" -c "import sys,struct,platform; assert sys.version_info[:2] in ((3,12),(3,13)) and struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64')"
if errorlevel 1 goto fail
if /i "%~1"=="--offline" goto offline
if exist "wheelhouse\*.whl" goto offline
echo Build PC only: downloading dependencies into local build venv.
".build_venv\Scripts\python.exe" -m pip --disable-pip-version-check install -r requirements-build.txt
if errorlevel 1 goto fail
goto build
:offline
echo Offline build: using approved wheelhouse only.
".build_venv\Scripts\python.exe" -m pip --disable-pip-version-check install --no-index --find-links "%~dp0wheelhouse" -r requirements-build.txt
if errorlevel 1 goto fail
:build
".build_venv\Scripts\python.exe" build_portable.py
if errorlevel 1 goto fail
echo SUCCESS. See release folder.
pause
exit /b 0
:fail
echo BUILD FAILED. Use an approved Windows x64 PC with Python 3.12/3.13 and Tk.
echo Check build output above. Do not copy an incomplete dist folder.
pause
exit /b 1
