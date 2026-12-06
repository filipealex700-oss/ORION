@echo off
chcp 65001 >nul
cd /d "%~dp0.."
set PATH=%PATH%;%CD%\venv310\Lib\site-packages\nvidia\cublas\bin
set PATH=%PATH%;%CD%\venv310\Lib\site-packages\nvidia\cuda_runtime\bin
set PATH=%PATH%;%CD%\venv310\Lib\site-packages\nvidia\cudnn\bin
call venv310\Scripts\activate.bat
python main.py %*
if errorlevel 1 pause
