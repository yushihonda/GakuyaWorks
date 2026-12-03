@echo off
setlocal
if defined PYTHONPATH set "PYTHONPATH=;%PYTHONPATH%"
set "PYTHONPATH=%~dp0..%PYTHONPATH%"
python -X utf8 -P -m studio %*
exit /b %errorlevel%
