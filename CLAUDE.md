# ORION — notas para agentes de código

Assistente pessoal local para Windows. Voz (Whisper fine-tuned PT + Edge TTS),
cérebro (Ollama), memória SQLite, ferramentas Windows, Home Assistant, Obsidian,
módulo Rust para embeddings.

## Estrutura

- `main.py` — entry point (adiciona `app/` ao `sys.path`)
- `app/` — aplicação ORION: `nucleo.py` (loop), `voice.py`, `brain.py`, `tools.py`,
  `memory.py`, `gui.py` (app desktop), `preparacao.py`, `config.py` (`BASE` = raiz)
- `launchers/` — `.bat` de arranque (fazem `cd` para a raiz)
- `dados/` — bases de dados (`orion_*.db`, `telemetry.db`) e `orion.log`
- `configs/`, `docs/`, `scripts/`, `utils/`, `rust/`, `rust_modules/`, `skills/`, `plugins/`

## Arquitetura (fluxo principal)

- `app/main.py`→`app/nucleo.py` — loop principal, orquestração
- `app/voice.py` — captura de áudio, Whisper (faster-whisper CT2 preferido via `model.bin`), TTS (Edge TTS → fallback SAPI)
- `app/brain.py` — prompt do sistema, chamadas Ollama, loop de ferramentas (2 iterações)
- `app/routing.py` + `scripts/treinar_router.py` — roteamento multi-modelo (rede neural `modelos/router_nn.pkl` + palavras-chave)
- `app/tools.py` — ferramentas executáveis (pesquisa Bing, crypto CoinGecko, Windows, etc.)
- `app/memory.py`, `app/aprendizagem.py` — memória SQLite e aprendizagem
- `app/config.py` / `config.json` — configuração; segredos via `.env` (`ORION_LANGFLOW_API_KEY`, `ORION_HA_TOKEN`)

## Regras importantes

- **Nunca commitar**: `.env`, `config.json` (usar `config.example.json`), `*.db`, `modelos/` binários,
  `whisper-portuguese-finetuned/` (adaptador regenerável), datasets, venvs, `Vault/`, `projetos/`.
- Caminhos sempre relativos a `config.BASE`/`__file__` — nunca paths absolutos de máquina.
- Windows-first: PowerShell/Batch. Launchers `.bat` em `launchers/`.
- Whisper: preferir CTranslate2 (`model.bin`) como motor principal; HF/Transformers é fallback.
  Pipeline de retreino: `scripts/fine_tune_whisper.py` → `scripts/build_ct2.py` → `scripts/run_ct2_convert.py`.
- Dois venvs possíveis: `venv` (CPU torch) e `venv310` (CUDA torch). GPU Whisper requer
  `faster-whisper` + `ctranslate2` com CUDA; `voice.py` regista DLLs NVIDIA automaticamente.

## Verificação

- Sintaxe: `python -m py_compile <ficheiro>`
- Sem testes automatizados formais — testar via `launchers/iniciar.bat --texto`
- GPU: `nvidia-smi` para VRAM; Ollama: `ollama ps`
