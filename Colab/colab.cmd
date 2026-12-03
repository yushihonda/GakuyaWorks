@echo off
wsl.exe -d Ubuntu --cd "%~dp0.." -- bash ./Live3D/bin/colab-wsl %*
exit /b %errorlevel%
