@echo off
rem Runs track.py (next to this file) with Python 3.11 or newer.
rem Set TRACK_PYTHON to choose the interpreter explicitly.
setlocal
if defined TRACK_PYTHON goto custom
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
if errorlevel 1 goto trypy
python "%~dp0track.py" %*
exit /b %ERRORLEVEL%
:trypy
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
if errorlevel 1 goto missing
py -3 "%~dp0track.py" %*
exit /b %ERRORLEVEL%
:custom
"%TRACK_PYTHON%" "%~dp0track.py" %*
exit /b %ERRORLEVEL%
:missing
echo track: needs Python 3.11 or newer. Install it or set TRACK_PYTHON. 1>&2
exit /b 127
