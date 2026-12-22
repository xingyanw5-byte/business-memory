@echo off
setlocal
pushd "%~dp0" || exit /b 1
py -3 -c "import sys;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if not errorlevel 1 (
    py -3 -X utf8 install.py --menu
    goto finish
)
python -c "import sys;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if errorlevel 1 (
    echo Python 3.10+ required. https://www.python.org/downloads/
    popd
    pause
    exit /b 1
)
python -X utf8 install.py --menu
:finish
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
