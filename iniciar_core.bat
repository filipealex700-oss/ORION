@echo off
setlocal
cd /d "%~dp0"

echo === ORION Core v2 - A iniciar ===

REM --- 1. llama.cpp server (porta 8080) ---
netstat -ano | findstr ":8080" | findstr "LISTENING" >nul
if errorlevel 1 (
    echo A iniciar llama.cpp server...
    start "llama-server" /min cmd /c "llama serve -m "C:\Users\filip\.cache\huggingface\hub\models--Qwen--Qwen2.5-3B-Instruct-GGUF\snapshots\7dabda4d13d513e3e842b20f0d435c732f172cbe\qwen2.5-3b-instruct-q4_k_m.gguf" --port 8080 --ctx-size 2048 --n-gpu-layers 999"
    timeout /t 8 /nobreak >nul
) else (
    echo llama.cpp ja esta a correr.
)

REM --- 2. Ollama (porta 11434, para embeddings) ---
netstat -ano | findstr ":11434" | findstr "LISTENING" >nul
if errorlevel 1 (
    echo A iniciar Ollama...
    start "ollama" /min cmd /c "ollama serve"
    timeout /t 5 /nobreak >nul
) else (
    echo Ollama ja esta a correr.
)

REM --- 3. ORION Core ---
echo.
echo A iniciar ORION Core...
venv310\Scripts\python.exe -m orion.app.system

endlocal
