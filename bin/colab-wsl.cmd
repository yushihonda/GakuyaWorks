@echo off
wsl.exe -d Ubuntu --cd "%~dp0.." -- bash ./bin/colab-wsl %*
exit /b %errorlevel%
