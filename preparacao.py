"""Preparação do ORION: 3 passos de verificação antes de arrancar a app.

Passo 1 - Ollama: servidor de embeddings (porta 11434) + modelo nomic-embed-text.
Passo 2 - API: servidor llama.cpp (porta 8080) com o modelo GGUF.
Passo 3 - IA: modelos de voz/LLM presentes, GPU, prontidão geral.

Cada passo pode tentar arrancar o serviço em falta. reportar(indice, estado, msg)
recebe estado em {"pendente", "a_trabalhar", "ok", "aviso", "erro"}.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import config as cfg_mod

SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE = Path(cfg_mod.BASE)


def _get(url: str, timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return 200 <= r.status < 500
    except Exception:
        return False


def _post_json(url: str, payload: dict, timeout: float = 5.0):
    import requests
    return requests.post(url, json=payload, timeout=timeout)


def _iniciar_processo(cmd: list[str], cwd: str | None = None) -> subprocess.Popen:
    """Arranca um processo destacado (sem janela de consola)."""
    flags = SEM_JANELA | getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return subprocess.Popen(
        cmd, cwd=cwd, creationflags=flags,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _esperar(url: str, timeout: float, passo: float = 1.0) -> bool:
    fim = time.time() + timeout
    while time.time() < fim:
        if _get(url):
            return True
        time.sleep(passo)
    return False


# ---------------------------------------------------------------------------
# Passo 1 — Ollama
# ---------------------------------------------------------------------------

def _ollama_tags() -> list[str]:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as r:
            data = json.loads(r.read().decode())
        return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return []


def passo_ollama(cfg: dict, reportar) -> bool:
    """Garante o Ollama no ar e o modelo de embeddings."""
    reportar(0, "a_trabalhar", "A verificar Ollama (embeddings)...")
    modelos = _ollama_tags()
    if modelos:
        reportar(0, "ok", f"Ollama ativo ({len(modelos)} modelos)")
    else:
        reportar(0, "a_trabalhar", "Ollama parado — a arrancar...")
        try:
            _iniciar_processo(["ollama", "serve"])
        except FileNotFoundError:
            reportar(0, "erro", "Ollama não encontrado no PATH")
            return False
        if not _esperar("http://localhost:11434/api/tags", timeout=30):
            reportar(0, "erro", "Ollama não respondeu em 30s")
            return False
        modelos = _ollama_tags()
        reportar(0, "ok", "Ollama arrancado")

    emb = cfg.get("modelo_embeddings", "nomic-embed-text")
    if not any(emb.split(":")[0] in m for m in modelos):
        reportar(0, "aviso", f"Modelo '{emb}' em falta — a descarregar...")
        try:
            subprocess.run(["ollama", "pull", emb], timeout=600,
                           creationflags=SEM_JANELA, check=False)
        except Exception as e:
            reportar(0, "aviso", f"Não foi possível descarregar '{emb}': {e}")
            return True  # embeddings degradam, não é fatal
        if any(emb.split(":")[0] in m for m in _ollama_tags()):
            reportar(0, "ok", f"Modelo '{emb}' pronto")
        else:
            reportar(0, "aviso", f"'{emb}' continua em falta — memória limitada")
    return True


# ---------------------------------------------------------------------------
# Passo 2 — API llama.cpp
# ---------------------------------------------------------------------------

def _encontrar_gguf(cfg: dict) -> Path | None:
    """Localiza o ficheiro GGUF do modelo principal."""
    nome = cfg.get("modelo_llm", "")
    # 1) caminho explícito na config
    for chave in ("modelo_llm_path", "llama_model_path", "modelo_path"):
        p = cfg.get(chave)
        if p and Path(p).exists():
            return Path(p)
    # 2) pasta modelos/ do projeto
    for pasta in (BASE / "modelos", BASE):
        if nome:
            cand = pasta / nome
            if cand.exists():
                return cand
            for gg in pasta.glob("*.gguf"):
                if gg.stem.lower() in nome.lower() or nome.lower() in gg.stem.lower():
                    return gg
    # 3) cache HuggingFace (models--*GGUF*)
    hf = Path(os.path.expanduser("~/.cache/huggingface/hub"))
    if hf.exists():
        for snap in hf.glob("models--*GGUF*/snapshots/*/*.gguf"):
            if not nome or nome.lower() in snap.name.lower():
                return snap
        ggs = list(hf.glob("models--*GGUF*/snapshots/*/*.gguf"))
        if ggs:
            return ggs[0]
    return None


def passo_api(cfg: dict, reportar) -> bool:
    """Garante o servidor llama.cpp no ar com o modelo carregado."""
    url = cfg.get("llama_url", "http://localhost:8080").rstrip("/")
    reportar(1, "a_trabalhar", "A verificar API llama.cpp...")

    if _get(f"{url}/health"):
        reportar(1, "ok", f"API ativa em {url}")
        return True

    gguf = _encontrar_gguf(cfg)
    if not gguf:
        reportar(1, "erro", "Modelo GGUF não encontrado (modelos/ ou cache HF)")
        return False

    reportar(1, "a_trabalhar", f"A arrancar llama.cpp com {gguf.name}...")
    cmd = [
        "llama", "serve", "-m", str(gguf),
        "--port", "8080",
        "--ctx-size", "2048",
        "--n-gpu-layers", "999",
    ]
    try:
        _iniciar_processo(cmd)
    except FileNotFoundError:
        reportar(1, "erro", "llama.cpp não encontrado no PATH")
        return False

    # o modelo demora a carregar na GPU
    reportar(1, "a_trabalhar", "A carregar o modelo na GPU (pode demorar)...")
    if _esperar(f"{url}/health", timeout=90, passo=2.0):
        reportar(1, "ok", "API pronta — modelo carregado")
        return True
    reportar(1, "erro", "llama.cpp não ficou pronto em 90s")
    return False


# ---------------------------------------------------------------------------
# Passo 3 — Preparação da IA
# ---------------------------------------------------------------------------

def passo_ia(cfg: dict, reportar) -> bool:
    """Verifica que todos os componentes de IA estão prontos."""
    reportar(2, "a_trabalhar", "A preparar a IA...")
    problemas = []

    # LLM principal acessível?
    url = cfg.get("llama_url", "http://localhost:8080").rstrip("/")
    if not _get(f"{url}/health"):
        problemas.append("API llama.cpp não responde")

    # Modelo de embeddings no Ollama?
    emb = cfg.get("modelo_embeddings", "nomic-embed-text")
    if not any(emb.split(":")[0] in m for m in _ollama_tags()):
        problemas.append(f"embeddings '{emb}' em falta no Ollama")

    # Whisper: modelo fine-tuned ou fallback
    whisper = cfg.get("whisper_modelo", "")
    pasta_whisper = BASE / "modelos" / whisper
    if whisper and not pasta_whisper.exists():
        # fallback faster-whisper descarrega sozinho, mas aviso se pasta configurada não existe
        if whisper not in ("small", "medium", "large-v3", "large-v3-turbo", "base", "tiny"):
            problemas.append(f"Whisper '{whisper}' não encontrado em modelos/")

    # GPU (opcional, só informa)
    gpu = ""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5, creationflags=SEM_JANELA,
        )
        if out.returncode == 0 and out.stdout.strip():
            gpu = out.stdout.strip().splitlines()[0]
    except Exception:
        pass

    if problemas:
        reportar(2, "aviso", "; ".join(problemas))
        return True  # degrada, não é fatal

    msg = "IA pronta"
    if gpu:
        msg += f" · GPU: {gpu}"
    reportar(2, "ok", msg)
    return True


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------

def verificar_e_preparar(reportar=None, cfg: dict | None = None) -> bool:
    """Corre os 3 passos. Devolve True se a IA pode arrancar.

    reportar(indice_0_a_2, estado, mensagem) — opcional, para a UI.
    """
    if reportar is None:
        reportar = lambda i, e, m: print(f"  [passo {i + 1}] {e}: {m}")
    if cfg is None:
        cfg = cfg_mod.carregar()

    ok1 = passo_ollama(cfg, reportar)
    ok2 = passo_api(cfg, reportar)
    if not (ok1 and ok2):
        return False
    return passo_ia(cfg, reportar)


if __name__ == "__main__":
    verificar_e_preparar()
