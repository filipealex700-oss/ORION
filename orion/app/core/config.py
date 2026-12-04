"""Configuracao avancada do ORION com deteccao de hardware."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .paths import get_cache_dir, get_config_dir, get_config_path, get_data_dir, get_legacy_config_path


@dataclass(slots=True)
class GpuInfo:
    """Metadados de GPU detetada."""
    vendor: str = ""
    name: str = ""
    vram_gb: float = 0.0
    compute_capability: str = ""
    count: int = 0


@dataclass(slots=True)
class HardwareInfo:
    """Hardware do sistema detetado."""
    platform: str = ""
    cpu_brand: str = ""
    cpu_count: int = 0
    ram_gb: float = 0.0
    gpu: Optional[GpuInfo] = None


def _run_cmd(cmd: List[str]) -> str:
    """Executa um comando e retorna stdout limpo."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def _detect_nvidia_gpu() -> Optional[GpuInfo]:
    if not shutil.which("nvidia-smi"):
        return None
    raw = _run_cmd([
        "nvidia-smi",
        "--query-gpu=name,memory.total,count,compute_cap",
        "--format=csv,noheader,nounits",
    ])
    if not raw:
        return None
    try:
        first_line = raw.splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        name = parts[0]
        vram_mb = float(parts[1])
        count = int(parts[2])
        compute_capability = parts[3] if len(parts) > 3 else ""
        return GpuInfo(
            vendor="nvidia",
            name=name,
            vram_gb=round(vram_mb / 1024, 1),
            compute_capability=compute_capability,
            count=count,
        )
    except (IndexError, ValueError):
        return None


def _detect_amd_gpu() -> Optional[GpuInfo]:
    if not shutil.which("rocm-smi"):
        return None
    raw = _run_cmd(["rocm-smi", "--showproductname"])
    if not raw:
        return None
    name = raw.splitlines()[0] if raw else "AMD GPU"
    return GpuInfo(vendor="amd", name=name)


def _detect_cpu() -> tuple:
    try:
        cpu_count = os.cpu_count() or 1
        if platform.system() == "Windows":
            raw = _run_cmd(["wmic", "cpu", "get", "name"])
            if raw:
                lines = raw.strip().split("\n")
                if len(lines) > 1:
                    return lines[1].strip(), cpu_count
        elif platform.system() == "Darwin":
            raw = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
            if raw:
                return raw.strip(), cpu_count
        else:
            raw = _run_cmd(["cat", "/proc/cpuinfo"])
            if raw:
                for line in raw.split("\n"):
                    if "model name" in line:
                        return line.split(":")[1].strip(), cpu_count
    except Exception:
        pass
    return platform.processor() or "Unknown CPU", cpu_count


def _detect_ram() -> float:
    try:
        if platform.system() == "Windows":
            raw = _run_cmd(["wmic", "computersystem", "get", "totalphysicalmemory"])
            if raw:
                lines = raw.strip().split("\n")
                if len(lines) > 1:
                    bytes_val = float(lines[1].strip())
                    return round(bytes_val / (1024 ** 3), 1)
        elif platform.system() == "Darwin":
            raw = _run_cmd(["sysctl", "-n", "hw.memsize"])
            if raw:
                bytes_val = float(raw.strip())
                return round(bytes_val / (1024 ** 3), 1)
        else:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 0.0


def detect_hardware() -> HardwareInfo:
    """Deteta o hardware do sistema."""
    cpu_brand, cpu_count = _detect_cpu()
    ram_gb = _detect_ram()
    gpu = _detect_nvidia_gpu() or _detect_amd_gpu()

    return HardwareInfo(
        platform=platform.system(),
        cpu_brand=cpu_brand,
        cpu_count=cpu_count,
        ram_gb=ram_gb,
        gpu=gpu,
    )


@dataclass(slots=True)
class EngineConfig:
    """Configuracao do engine de inferencia."""
    engine_type: str = "llama_cpp"
    model: str = ""
    url: str = "http://localhost:8080"
    api_key: str = ""
    temperature: float = 0.7
    max_tokens: int = 2048
    context_length: int = 4096
    gpu_layers: int = -1
    threads: int = 0


@dataclass(slots=True)
class MemoryConfig:
    """Configuracao do sistema de memoria."""
    backend: str = "sqlite"
    db_path: str = ""
    embedding_model: str = "nomic-embed-text"
    chunk_size: int = 512
    chunk_overlap: int = 64
    max_results: int = 5


@dataclass(slots=True)
class VoiceConfig:
    """Configuracao do sistema de voz."""
    enabled: bool = True
    whisper_model: str = "small"
    whisper_device: str = "auto"
    tts_engine: str = "edge"
    tts_voice: str = "pt-BR-FranciscaNeural"
    wake_word: str = "orion"
    silence_threshold: float = 0.5
    sample_rate: int = 16000


@dataclass(slots=True)
class SecurityConfig:
    """Configuracao de seguranca."""
    enabled: bool = True
    sandbox_mode: bool = True
    allowed_tools: List[str] = field(default_factory=list)
    blocked_tools: List[str] = field(default_factory=list)
    max_file_size_mb: int = 10
    allowed_paths: List[str] = field(default_factory=list)


@dataclass(slots=True)
class LearningConfig:
    """Configuracao do sistema de aprendizagem."""
    enabled: bool = True
    auto_learn: bool = True
    learning_rate: float = 0.1
    min_feedback_threshold: float = 0.5
    consolidation_interval: int = 3600
    max_training_samples: int = 1000


@dataclass(slots=True)
class OrchestratorConfig:
    """Configuracao do orquestrador de agentes."""
    enabled: bool = True
    max_agents: int = 4
    agent_timeout: int = 300
    enable_planning: bool = True
    enable_reflection: bool = True


@dataclass(slots=True)
class TelemetryConfig:
    """Configuracao de telemetria."""
    enabled: bool = True
    collect_energy: bool = False
    collect_gpu_metrics: bool = True
    telemetry_path: str = "telemetry.db"
    retention_days: int = 30


@dataclass(slots=True)
class OrionConfig:
    """Configuracao principal do ORION."""
    hardware: HardwareInfo = field(default_factory=lambda: HardwareInfo())
    engine: EngineConfig = field(default_factory=EngineConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    learning: LearningConfig = field(default_factory=LearningConfig)
    orchestrator: OrchestratorConfig = field(default_factory=OrchestratorConfig)
    telemetry: TelemetryConfig = field(default_factory=TelemetryConfig)

    data_dir: str = field(default_factory=lambda: str(get_data_dir()))
    config_dir: str = field(default_factory=lambda: str(get_config_dir()))
    config_path: str = field(default_factory=lambda: str(get_legacy_config_path()))

    version: str = "2.0.0"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hardware": {
                "platform": self.hardware.platform,
                "cpu_brand": self.hardware.cpu_brand,
                "cpu_count": self.hardware.cpu_count,
                "ram_gb": self.hardware.ram_gb,
                "gpu": {
                    "vendor": self.hardware.gpu.vendor if self.hardware.gpu else "",
                    "name": self.hardware.gpu.name if self.hardware.gpu else "",
                    "vram_gb": self.hardware.gpu.vram_gb if self.hardware.gpu else 0,
                    "compute_capability": self.hardware.gpu.compute_capability if self.hardware.gpu else "",
                    "count": self.hardware.gpu.count if self.hardware.gpu else 0,
                } if self.hardware.gpu else None,
            },
            "engine": {
                "engine_type": self.engine.engine_type,
                "model": self.engine.model,
                "url": self.engine.url,
                "temperature": self.engine.temperature,
                "max_tokens": self.engine.max_tokens,
                "context_length": self.engine.context_length,
                "gpu_layers": self.engine.gpu_layers,
                "threads": self.engine.threads,
            },
            "memory": {
                "backend": self.memory.backend,
                "db_path": self.memory.db_path,
                "embedding_model": self.memory.embedding_model,
                "chunk_size": self.memory.chunk_size,
                "chunk_overlap": self.memory.chunk_overlap,
                "max_results": self.memory.max_results,
            },
            "voice": {
                "enabled": self.voice.enabled,
                "whisper_model": self.voice.whisper_model,
                "whisper_device": self.voice.whisper_device,
                "tts_engine": self.voice.tts_engine,
                "tts_voice": self.voice.tts_voice,
                "wake_word": self.voice.wake_word,
            },
            "security": {
                "enabled": self.security.enabled,
                "sandbox_mode": self.security.sandbox_mode,
                "max_file_size_mb": self.security.max_file_size_mb,
            },
            "learning": {
                "enabled": self.learning.enabled,
                "auto_learn": self.learning.auto_learn,
                "learning_rate": self.learning.learning_rate,
            },
            "telemetry": {
                "enabled": self.telemetry.enabled,
                "collect_energy": self.telemetry.collect_energy,
                "collect_gpu_metrics": self.telemetry.collect_gpu_metrics,
            },
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OrionConfig":
        config = cls()

        if "hardware" in data:
            hw = data["hardware"]
            gpu_data = hw.get("gpu")
            config.hardware = HardwareInfo(
                platform=hw.get("platform", ""),
                cpu_brand=hw.get("cpu_brand", ""),
                cpu_count=hw.get("cpu_count", 0),
                ram_gb=hw.get("ram_gb", 0),
                gpu=GpuInfo(**gpu_data) if gpu_data else None,
            )

        if "engine" in data:
            config.engine = EngineConfig(**{k: v for k, v in data["engine"].items() if k in EngineConfig.__dataclass_fields__})
        if "memory" in data:
            config.memory = MemoryConfig(**{k: v for k, v in data["memory"].items() if k in MemoryConfig.__dataclass_fields__})
        if "voice" in data:
            config.voice = VoiceConfig(**{k: v for k, v in data["voice"].items() if k in VoiceConfig.__dataclass_fields__})
        if "security" in data:
            config.security = SecurityConfig(**{k: v for k, v in data["security"].items() if k in SecurityConfig.__dataclass_fields__})
        if "learning" in data:
            config.learning = LearningConfig(**{k: v for k, v in data["learning"].items() if k in LearningConfig.__dataclass_fields__})
        if "telemetry" in data:
            config.telemetry = TelemetryConfig(**{k: v for k, v in data["telemetry"].items() if k in TelemetryConfig.__dataclass_fields__})

        config.version = data.get("version", config.version)
        config.created_at = data.get("created_at", config.created_at)
        config.updated_at = data.get("updated_at", config.updated_at)

        return config

    def save(self, path: Optional[Path] = None) -> None:
        if path is None:
            path = Path(self.config_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.updated_at = time.time()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "OrionConfig":
        if path is None:
            # Tenta primeiro o config.json legado do ORION
            legacy = get_legacy_config_path()
            new_path = get_config_path()
            if legacy.exists() and not new_path.exists():
                # Migra config.json para o novo formato
                return cls._migrate_legacy(legacy)
            path = new_path

        if not path.exists():
            config = cls()
            config.hardware = detect_hardware()
            config._merge_legacy()
            config.save(path)
            return config

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        config = cls.from_dict(data)
        config._merge_legacy()
        return config

    def _merge_legacy(self) -> None:
        """Preenche campos vazios a partir do config.json legado do ORION."""
        try:
            legacy_path = get_legacy_config_path()
            if not legacy_path.exists():
                return
            with open(legacy_path, "r", encoding="utf-8") as f:
                legacy = json.load(f)
        except Exception:
            return

        if not self.engine.model:
            self.engine.model = legacy.get("modelo_llm", "") or legacy.get("modelo", "")
        if not self.engine.api_key:
            self.engine.api_key = legacy.get("openai_api_key", "") or legacy.get("api_key", "")
        if self.engine.url in ("", "http://localhost:8080") and legacy.get("llama_url"):
            self.engine.url = legacy["llama_url"]
        if not self.memory.db_path and legacy.get("memoria_db"):
            self.memory.db_path = legacy["memoria_db"]
        if not self.memory.embedding_model and legacy.get("modelo_embeddings"):
            self.memory.embedding_model = legacy["modelo_embeddings"]
        self.voice.wake_word = legacy.get("wake_word", self.voice.wake_word)
        self.voice.enabled = legacy.get("voz_ativa", self.voice.enabled)

    @classmethod
    def _migrate_legacy(cls, legacy_path: Path) -> "OrionConfig":
        """Migra o config.json legado do ORION para OrionConfig."""
        config = cls()
        config.hardware = detect_hardware()

        try:
            with open(legacy_path, "r", encoding="utf-8") as f:
                legacy = json.load(f)
        except Exception:
            legacy = {}

        # Mapeia campos relevantes
        config.engine.model = legacy.get("modelo_llm", "") or legacy.get("modelo", "")
        config.engine.url = legacy.get("llama_url", "http://localhost:8080")
        config.engine.engine_type = "llama_cpp" if config.engine.url else "ollama"
        config.engine.temperature = legacy.get("temperatura", 0.7)
        config.engine.max_tokens = legacy.get("max_tokens", 2048)

        config.memory.embedding_model = legacy.get("modelo_embeddings", "nomic-embed-text")
        db = legacy.get("memoria_db", "")
        if db:
            config.memory.db_path = str(Path(db))

        config.voice.enabled = legacy.get("voz_ativa", True)
        config.voice.wake_word = legacy.get("wake_word", "orion")

        config.save()
        return config


def load_config(path: Optional[Path] = None) -> OrionConfig:
    return OrionConfig.load(path)


def save_config(config: OrionConfig, path: Optional[Path] = None) -> None:
    config.save(path)


__all__ = [
    "EngineConfig",
    "GpuInfo",
    "HardwareInfo",
    "OrionConfig",
    "LearningConfig",
    "MemoryConfig",
    "OrchestratorConfig",
    "SecurityConfig",
    "TelemetryConfig",
    "VoiceConfig",
    "detect_hardware",
    "load_config",
    "save_config",
]
