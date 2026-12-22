@echo off
setlocal
pushd "%~dp0"
python -X utf8 "skills\business-memory\scripts\memory.py" demo
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
