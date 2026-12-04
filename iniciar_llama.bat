@echo off
setlocal
set MODEL_PATH=C:\Users\filip\.cache\huggingface\hub\models--Qwen--Qwen2.5-3B-Instruct-GGUF\snapshots\7dabda4d13d513e3e842b20f0d435c732f172cbe\qwen2.5-3b-instruct-q4_k_m.gguf
llama serve -m "%MODEL_PATH%" --port 8080 --ctx-size 2048 --n-gpu-layers 999
endlocal
