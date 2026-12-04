"""Ponte para os modulos legacy do ORION (tools.py, voice.py, skills.py, seguranca.py).

Reutiliza o codigo existente e expoe-o a nova arquitetura orion.app,
preenchendo o tools.CTX que as ferramentas esperam.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# Garante que a raiz do projeto esta no path para importar os modulos legacy
# orion/app/legacy.py -> parents: app, orion, <project_root>
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


class LegacyContext:
    """Contexto legacy partilhado pelas ferramentas e modulos antigos."""

    def __init__(self):
        self.cfg: Dict[str, Any] = {}
        self.memoria = None
        self.defs = None
        self.voz = None
        self.seg = None
        self.skills = None
        self.aprend = None
        self.tools_module = None
        self._ready = False

    def setup(self, modo_texto: bool = True, emitir: Optional[Callable] = None,
              voice_full: bool = False) -> bool:
        """Inicializa todos os modulos legacy. Devolve True em sucesso."""
        if self._ready:
            return True

        emitir = emitir or (lambda *a, **k: None)

        try:
            import config as cfg_mod
            import tools as tools_mod
            import seguranca as sec_mod
            import skills as skills_mod
            import memory as mem_mod
            import definicoes as defs_mod
            import voice as voice_mod
        except ImportError as e:
            print(f"[legacy] Modulos legacy indisponiveis: {e}")
            return False

        self.tools_module = tools_mod

        # Config flat do config.json
        try:
            self.cfg = cfg_mod.carregar()
        except Exception:
            self.cfg = {}

        # Memoria legacy (SQLite + embeddings via Ollama)
        try:
            db_path = os.path.join(str(cfg_mod.BASE), "orion_memoria.db")
            self.memoria = mem_mod.Memoria(db_path, self.cfg.get("modelo_embeddings", "nomic-embed-text"))
        except Exception as e:
            print(f"[legacy] Memoria legacy falhou: {e}")
            self.memoria = None

        # Definicoes (programas, processos, vozes)
        try:
            self.defs = defs_mod.Definicoes(self.cfg)
        except Exception as e:
            print(f"[legacy] Definicoes falhou: {e}")
            self.defs = None

        # Seguranca
        try:
            self.seg = sec_mod.obter(self.cfg)
            self.seg.ao_alerta(lambda g, m: emitir("sistema", f"Alerta [{g}]: {m}"))
            self.seg.iniciar()
        except Exception as e:
            print(f"[legacy] Seguranca falhou: {e}")
            self.seg = None

        # Skills (precisam da memoria legacy para embeddings)
        try:
            skills_dir = os.path.join(str(cfg_mod.BASE), "skills")
            if self.memoria is not None:
                self.skills = skills_mod.Skills(
                    skills_dir, self.memoria,
                    min_score=self.cfg.get("skills_min_score", 0.55),
                )
        except Exception as e:
            print(f"[legacy] Skills falhou: {e}")
            self.skills = None

        # Voz: modo_texto=True => apenas TTS; voice_full=True => com microfone
        try:
            self.voz = voice_mod.Voz(
                self.cfg, self.defs, self.memoria,
                emitir=emitir, modo_texto=not voice_full,
            )
        except Exception as e:
            print(f"[legacy] Voz falhou: {e}")
            self.voz = None

        # Preenche o CTX que tools.py espera
        tools_mod.CTX.update(
            cfg=self.cfg,
            memoria=self.memoria,
            defs=self.defs,
            voz=self.voz,
            seguranca=self.seg,
            skills=self.skills,
            ultima={},
        )
        tools_mod.carregar_plugins()

        self._ready = True
        return True

    def shutdown(self) -> None:
        try:
            if self.voz is not None:
                self.voz.parar()
        except Exception:
            pass
        try:
            if self.seg is not None:
                self.seg.parar()
        except Exception:
            pass

    @property
    def tools(self) -> Dict[str, Any]:
        """Devolve as ferramentas legacy registadas."""
        if self.tools_module is None:
            return {}
        return self.tools_module.FERRAMENTAS

    def executar_tool(self, nome: str, args: Dict[str, Any], origem: str = "assistente") -> str:
        """Executa uma ferramenta legacy de forma sincrona."""
        if self.tools_module is None:
            return f"Ferramentas indisponiveis."
        return self.tools_module.executar(nome, args or {}, origem=origem)

    def create_cerebro(self):
        """Cria uma instancia do Cerebro legacy (brain.py) com ferramentas."""
        if self.tools_module is None or self.memoria is None or self.defs is None:
            return None
        try:
            import brain as brain_mod
            cerebro = brain_mod.Cerebro(
                self.cfg,
                self.memoria,
                self.tools_module.FERRAMENTAS,
                self.tools_module.executar,
                self.defs,
                skills=self.skills,
            )
            return cerebro
        except Exception as e:
            print(f"[legacy] Falha ao criar Cerebro: {e}")
            return None

    def tool_schemas(self) -> str:
        """Descricao textual das ferramentas para incluir em prompts."""
        if self.tools_module is None:
            return ""
        linhas = []
        for nome, f in self.tools_module.FERRAMENTAS.items():
            params = f.get("parametros") or {}
            params_str = ", ".join(f"{k}: {v}" for k, v in params.items()) if params else "nenhum"
            linhas.append(f"- {nome}({params_str}): {f.get('descricao', '')}")
        return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Wrappers async para uso pelos agentes
# ---------------------------------------------------------------------------

def make_tool_wrappers(legacy: LegacyContext, allowed: Optional[set] = None) -> Dict[str, Callable]:
    """Cria wrappers async para as ferramentas legacy, prontos para os agentes.

    Cada wrapper aceita **kwargs e devolve ToolResult.
    """
    from .core.types import ToolResult

    tools = {}
    ferramentas = legacy.tools

    for nome in ferramentas:
        if allowed is not None and nome not in allowed:
            continue

        def _make(n):
            async def call(**kwargs):
                loop = asyncio.get_event_loop()
                try:
                    result = await loop.run_in_executor(
                        None, legacy.executar_tool, n, kwargs, "assistente"
                    )
                    return ToolResult(tool_name=n, content=str(result), success=True)
                except Exception as e:
                    return ToolResult(
                        tool_name=n,
                        content=f"Erro: {e}",
                        success=False,
                    )
            return call

        tools[nome] = _make(nome)

    return tools


__all__ = ["LegacyContext", "make_tool_wrappers"]
