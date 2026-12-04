"""Sistema principal do ORION - orquestra todos os componentes."""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional

from .core.config import OrionConfig, load_config
from .core.events import EventType, get_event_bus, publish_event, subscribe_event
from .core.registry import get_agent_registry, get_engine_registry, get_memory_registry
from .core.types import AgentConfig, AgentType, Message, Role
from .legacy import LegacyContext, make_tool_wrappers
from .telemetry.store import TelemetryStore
from .agents.orchestrator import OrchestratorAgent
from .engine.base import BaseEngine
from .memory.base import BaseMemory


class OrionSystem:
    """Sistema principal do ORION."""

    def __init__(self, config: Optional[OrionConfig] = None,
                 voice_full: bool = False, use_legacy: bool = True):
        self.config = config or load_config()
        self.event_bus = get_event_bus()
        self._running = False

        self.engine: Optional[BaseEngine] = None
        self.memory: Optional[BaseMemory] = None
        self.orchestrator: Optional[OrchestratorAgent] = None
        self.agents: Dict[str, Any] = {}

        self.agent_registry = get_agent_registry()
        self.engine_registry = get_engine_registry()
        self.memory_registry = get_memory_registry()

        # Sistemas legacy (tools, voz, skills, seguranca)
        self.voice_full = voice_full
        self.legacy = LegacyContext() if use_legacy else None
        self.tool_wrappers: Dict[str, Any] = {}
        self.cerebro = None

        # Telemetria
        self.telemetry = TelemetryStore(
            db_path=self.config.telemetry.telemetry_path
            if self.config.telemetry.enabled else ":memory:"
        )

        self._session_id = ""
        self._subscribe_events()

    def _subscribe_events(self) -> None:
        subscribe_event(EventType.SYSTEM_ERROR, self._on_system_error)
        subscribe_event(EventType.AGENT_RESPOND, self._on_agent_respond)
        if self.config.telemetry.enabled:
            subscribe_event(EventType.TELEMETRY_RECORD, self._on_telemetry)

    async def start(self) -> None:
        if self._running:
            return

        print("A iniciar ORION...")
        self.event_bus.start()

        await self._initialize_engine()
        await self._initialize_memory()

        # Contexto legacy (tools, voz, skills, seguranca)
        if self.legacy is not None:
            ok = self.legacy.setup(
                modo_texto=not self.voice_full,
                voice_full=self.voice_full,
            )
            if ok:
                print("Modulos legacy carregados (tools, voz, skills, seguranca).")
                self.tool_wrappers = make_tool_wrappers(self.legacy)
                print(f"{len(self.tool_wrappers)} ferramentas disponiveis.")
                self.cerebro = self.legacy.create_cerebro()
                if self.cerebro:
                    print("Cerebro legacy (brain.py) ativo.")

        if self.config.telemetry.enabled:
            self.telemetry.initialize()

        await self._initialize_orchestrator()
        await self._initialize_agents()

        self._running = True
        publish_event(EventType.SYSTEM_START, {
            "message": "ORION iniciado",
            "version": "2.0.0",
        }, source="orion")

        print("ORION pronto.")

    async def stop(self) -> None:
        if not self._running:
            return

        print("A parar ORION...")

        for agent in self.agents.values():
            try:
                agent.stop()
            except Exception:
                pass

        for agent in self.agents.values():
            if hasattr(agent, "_monitoring_tasks"):
                for task in list(agent._monitoring_tasks.values()):
                    task.cancel()

        if self.engine:
            try:
                await self.engine.close()
            except Exception:
                pass

        if self.memory:
            try:
                await self.memory.close()
            except Exception:
                pass

        if self.legacy is not None:
            self.legacy.shutdown()

        self.telemetry.close()
        self.event_bus.stop()
        self._running = False

        publish_event(EventType.SYSTEM_STOP, {"message": "ORION parado"}, source="orion")
        print("ORION parado.")

    async def _initialize_engine(self) -> None:
        engine_type = self.config.engine.engine_type
        self._apply_legacy_config()

        engine_class = self.engine_registry.get(engine_type)
        if not engine_class:
            raise ValueError(f"Engine '{engine_type}' nao encontrado")

        self.engine = engine_class(self.config.engine)
        await self.engine.initialize()
        print(f"Engine '{engine_type}' inicializado.")

    def _apply_legacy_config(self) -> None:
        """Completa campos em falta a partir do config.json legado."""
        try:
            from .core.paths import get_legacy_config_path
            import json
            legacy_path = get_legacy_config_path()
            if not legacy_path.exists():
                return
            with open(legacy_path, "r", encoding="utf-8") as f:
                legacy = json.load(f)

            if not self.config.engine.model:
                self.config.engine.model = legacy.get("modelo_llm", "") or legacy.get("modelo", "")
            if not self.config.engine.api_key:
                self.config.engine.api_key = legacy.get("openai_api_key", "") or legacy.get("api_key", "")
            if self.config.engine.url in ("", "http://localhost:8080") and legacy.get("llama_url"):
                self.config.engine.url = legacy["llama_url"]
        except Exception as e:
            print(f"Aviso: falha ao ler config legado: {e}")

    async def _initialize_memory(self) -> None:
        memory_backend = self.config.memory.backend

        memory_class = self.memory_registry.get(memory_backend)
        if not memory_class:
            raise ValueError(f"Memory backend '{memory_backend}' nao encontrado")

        self.memory = memory_class(self.config.memory, db_path=self.config.memory.db_path)
        await self.memory.initialize()
        print(f"Memory backend '{memory_backend}' inicializado.")

    async def _initialize_orchestrator(self) -> None:
        self.tool_prompt = self._build_tool_prompt()

        orchestrator_config = AgentConfig(
            agent_type=AgentType.ORCHESTRATOR,
            name="orchestrator",
            description="Agente orquestrador principal",
            model=self.config.engine.model,
            max_tokens=self.config.engine.max_tokens,
            temperature=self.config.engine.temperature,
            system_prompt=self._agent_system_prompt(
                "Es o ORION Orchestrator, um agente que coordena outros agentes. "
                "Analisa queries complexas e delega para os agentes adequados."
            ),
        )

        self.orchestrator = OrchestratorAgent(
            orchestrator_config,
            self.engine,
            self.tool_wrappers,
            cerebro=self.cerebro,
        )
        print("Orquestrador inicializado.")

    async def _initialize_agents(self) -> None:
        for agent_type in [
            AgentType.SIMPLE,
            AgentType.RESEARCH,
            AgentType.CODE,
            AgentType.MONITOR,
            AgentType.PROACTIVE,
        ]:
            try:
                agent_class = self.agent_registry.get(agent_type.value)
                if not agent_class:
                    print(f"Agente '{agent_type.value}' nao encontrado, a ignorar.")
                    continue

                agent_config = AgentConfig(
                    agent_type=agent_type,
                    name=f"{agent_type.value}_agent",
                    description=f"Agente {agent_type.value}",
                    model=self.config.engine.model,
                    max_tokens=self.config.engine.max_tokens,
                    temperature=self.config.engine.temperature,
                )

                agent = agent_class(agent_config, self.engine, self.tool_wrappers)
                # Injeta instrucoes de ferramentas no system prompt do agente
                agent.config.system_prompt = self._agent_system_prompt(
                    agent.config.system_prompt or f"Es o agente {agent_type.value} do ORION."
                )
                self.agents[agent_type.value] = agent
                print(f"Agente '{agent_type.value}' inicializado.")
            except Exception as e:
                print(f"Erro ao inicializar agente {agent_type.value}: {e}")

    # ------------------------------------------------------------------ prompts

    def _build_tool_prompt(self) -> str:
        """Constrói a descricao das ferramentas disponiveis para os agentes."""
        if not self.legacy or not self.tool_wrappers:
            return ""
        esquemas = self.legacy.tool_schemas()
        if not esquemas:
            return ""
        return (
            "\n\nFERRAMENTAS DISPONIVEIS (Windows/House):\n"
            f"{esquemas}\n\n"
            "Para usar uma ferramenta, escreve exatamente no formato:\n"
            "[TOOL: nome_da_ferramenta({\"arg\": \"valor\"})]\n"
            "Exemplo: [TOOL: hora_data()]\n"
            "So usa ferramentas quando a pergunta exigir acao real no sistema."
        )

    def _agent_system_prompt(self, base: str) -> str:
        """Adiciona instrucoes de ferramentas ao system prompt base."""
        if self.tool_prompt:
            return base + self.tool_prompt
        return base

    # ------------------------------------------------------------------ chat

    async def chat(self, message: str, session_id: str = "", speak: bool = False) -> str:
        if not self._running:
            raise RuntimeError("ORION nao esta a correr")

        if not session_id:
            session_id = self._session_id or uuid.uuid4().hex[:12]
            self._session_id = session_id

        try:
            user_msg = Message(role=Role.USER, content=message)
            await self.memory.store_message(user_msg, session_id)
        except Exception:
            pass

        # Recupera contexto relevante da memoria
        context = await self._build_context(message, session_id)

        try:
            # Caminho principal: Cerebro legacy (provado - ferramentas, memoria,
            # skills, seleccao dinamica). O orquestrador e usado para tarefas
            # explicitamente multi-agente.
            if self.cerebro is not None and not self._wants_orchestration(message):
                import asyncio as _aio
                loop = _aio.get_event_loop()
                extra_rota = ""
                if context:
                    extra_rota = f"\nContexto adicional:\n{context[:800]}"
                response = await loop.run_in_executor(
                    None, self.cerebro.responder, message, None, True, extra_rota, None
                )
            elif self.orchestrator:
                result = await self.orchestrator.run(message, {
                    "session_id": session_id,
                    "memory_context": context,
                })
                response = result.response
            else:
                response = await self._direct_chat(message, session_id, context)
        except Exception as e:
            response = f"Erro ao processar mensagem: {e}"
            publish_event(EventType.SYSTEM_ERROR, {
                "error": str(e),
                "message": message[:200],
            }, source="orion")

        try:
            assistant_msg = Message(role=Role.ASSISTANT, content=response)
            await self.memory.store_message(assistant_msg, session_id)
        except Exception:
            pass

        if speak and self.legacy and self.legacy.voz is not None:
            try:
                self.legacy.voz.falar(response)
            except Exception as e:
                print(f"Erro no TTS: {e}")

        return response

    @staticmethod
    def _wants_orchestration(message: str) -> bool:
        """Detecta queries que beneficiam de multi-agente explicitamente."""
        q = message.lower()
        keywords = [
            "planeia", "orquestra", "coordena", "plano de projeto",
            "research completo", "estudo profundo", "analise completa",
            "multi-agente", "varios agentes",
        ]
        return any(k in q for k in keywords)

    async def _build_context(self, message: str, session_id: str) -> str:
        """Constroi contexto a partir da memoria e skills."""
        parts = []

        # Memoria: top resultados relevantes
        try:
            if self.memory is not None:
                results = await self.memory.retrieve(message, top_k=3)
                if results:
                    mem_text = "\n".join(
                        f"- {r.get('content', '')[:200]}" for r in results
                    )
                    parts.append(f"Contexto da memoria:\n{mem_text}")
        except Exception:
            pass

        # Skills legacy: instrucao relevante se houver match
        try:
            if self.legacy and self.legacy.skills is not None:
                match = self.legacy.skills.buscar(message)
                if match:
                    nome, corpo = match
                    parts.append(f"Skill aplicada ({nome}):\n{corpo[:800]}")
        except Exception:
            pass

        return "\n\n".join(parts)

    async def _direct_chat(self, message: str, session_id: str = "",
                           context: str = "") -> str:
        """Chat direto sem orquestrador (fallback)."""
        system = (
            "Es o ORION, um assistente pessoal inteligente e prestavel. "
            "Responde de forma natural, calorosa e util em portugues. "
            "Se tens acesso a ferramentas, usa-as quando necessario."
        )
        if context:
            system += f"\n\n{context}"

        messages = [
            Message(role=Role.SYSTEM, content=system),
            Message(role=Role.USER, content=message),
        ]
        return await self.engine.generate(messages)

    async def chat_stream(self, message: str, session_id: str = ""):
        response = await self.chat(message, session_id)
        yield response

    def ouvir_voz(self, timeout: float = 15.0) -> Optional[str]:
        """Ouve uma frase do microfone (requer voice_full=True)."""
        if self.legacy is None or self.legacy.voz is None:
            return None
        import threading
        parar = threading.Event()

        def _ouvir():
            try:
                res = self.legacy.voz.ouvir(parar)
                if res:
                    self._voice_result = res.get("texto", "")
            except Exception as e:
                print(f"Erro no reconhecimento: {e}")
                self._voice_result = None

        self._voice_result = None
        t = threading.Thread(target=_ouvir, daemon=True)
        t.start()
        t.join(timeout=timeout)
        parar.set()
        return self._voice_result

    def falar(self, texto: str) -> None:
        """Fala um texto (TTS)."""
        if self.legacy and self.legacy.voz is not None:
            try:
                self.legacy.voz.falar(texto)
            except Exception as e:
                print(f"Erro no TTS: {e}")

    def get_status(self) -> Dict[str, Any]:
        status = {
            "running": self._running,
            "engine": self.engine.name if self.engine else None,
            "memory": self.memory.name if self.memory else None,
            "agents": list(self.agents.keys()),
            "session_id": self._session_id,
            "voice": self.legacy.voz is not None if self.legacy else False,
            "tools": len(self.tool_wrappers),
            "config": {
                "engine_type": self.config.engine.engine_type,
                "model": self.config.engine.model,
                "memory_backend": self.config.memory.backend,
            },
        }
        if self.config.telemetry.enabled:
            try:
                status["telemetry"] = self.telemetry.stats()
            except Exception:
                pass
        return status

    # ------------------------------------------------------------- eventos

    def _on_system_error(self, event) -> None:
        print(f"Erro do sistema: {event.data.get('error', '')}")

    def _on_agent_respond(self, event) -> None:
        agent = event.data.get("agent", "unknown")
        tools = event.data.get("tools_used", [])
        print(f"Agente {agent} respondeu (tools: {tools})")

    def _on_telemetry(self, event) -> None:
        # O engine ja criou um TelemetryRecord; o evento traz resumo.
        # Para registo completo, o engine pode ser melhorado para publicar o record.
        pass


_orion_system: Optional[OrionSystem] = None


def get_orion_system(**kwargs) -> OrionSystem:
    global _orion_system
    if _orion_system is None:
        _orion_system = OrionSystem(**kwargs)
    return _orion_system


async def main():
    orion = OrionSystem()
    try:
        await orion.start()
        print("ORION esta pronto. Escreve 'sair' para terminar.\n")
        while True:
            try:
                user_input = input("Tu: ").strip()
                if user_input.lower() in ["sair", "exit", "quit"]:
                    break
                if not user_input:
                    continue
                response = await orion.chat(user_input, speak=True)
                print(f"\nORION: {response}\n")
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Erro: {e}")
    finally:
        await orion.stop()


if __name__ == "__main__":
    asyncio.run(main())
