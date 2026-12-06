@echo off
chcp 65001 >nul
cd /d "%~dp0.."

echo Iniciando llama.cpp com GPU (port 8080)...
start "llama.cpp" llama serve -m "C:\Users\filip\.cache\huggingface\hub\models--Qwen--Qwen2.5-3B-Instruct-GGUF\snapshots\7dabda4d13d513e3e842b20f0d435c732f172cbe\qwen2.5-3b-instruct-q4_k_m.gguf" --port 8080 --ctx-size 2048 --n-gpu-layers 999

timeout /t 5 /nobreak >nul

echo Iniciando Ollama para embeddings (port 11434)...
start "Ollama" ollama serve

timeout /t 5 /nobreak >nul

echo A abrir a app ORION (a verificacao dos 3 passos corre dentro da janela)...
call venv310\Scripts\activate
python main.py
