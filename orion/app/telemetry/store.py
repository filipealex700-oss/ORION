"""Store SQLite para registos de telemetria."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.types import TelemetryRecord


class TelemetryStore:
    """Guarda registos de telemetria em SQLite."""

    def __init__(self, db_path: str = "telemetry.db"):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def initialize(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                model_id TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                latency_seconds REAL,
                ttft REAL,
                throughput_tok_per_sec REAL,
                engine TEXT,
                agent TEXT,
                is_streaming INTEGER,
                metadata TEXT
            )
        """)
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(timestamp)")
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_engine ON telemetry(engine)")
        self._conn.commit()

    def record(self, rec: TelemetryRecord) -> None:
        if self._conn is None:
            self.initialize()
        self._conn.execute("""
            INSERT INTO telemetry
            (timestamp, model_id, prompt_tokens, completion_tokens, total_tokens,
             latency_seconds, ttft, throughput_tok_per_sec, engine, agent,
             is_streaming, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rec.timestamp, rec.model_id, rec.prompt_tokens, rec.completion_tokens,
            rec.total_tokens, rec.latency_seconds, rec.ttft,
            rec.throughput_tok_per_sec, rec.engine, rec.agent,
            1 if rec.is_streaming else 0,
            json.dumps(rec.metadata or {}, ensure_ascii=False),
        ))
        self._conn.commit()

    def recent(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._conn is None:
            return []
        rows = self._conn.execute(
            "SELECT * FROM telemetry ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def stats(self, since_seconds: float = 3600) -> Dict[str, Any]:
        """Estatisticas agregadas da ultima hora."""
        if self._conn is None:
            self.initialize()
        cutoff = time.time() - since_seconds
        row = self._conn.execute("""
            SELECT COUNT(*) as n,
                   AVG(latency_seconds) as avg_latency,
                   AVG(throughput_tok_per_sec) as avg_tps,
                   SUM(total_tokens) as total_tokens
            FROM telemetry WHERE timestamp > ?
        """, (cutoff,)).fetchone()
        return dict(row) if row else {}

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None


__all__ = ["TelemetryStore"]
