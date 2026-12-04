"""Backend de memoria SQLite para ORION."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.types import Message
from .base import BaseMemory


class SQLiteMemory(BaseMemory):
    """Backend de memoria usando SQLite."""

    def __init__(self, config=None, db_path: str = None):
        super().__init__(config, db_path)
        self._conn: Optional[sqlite3.Connection] = None

    @property
    def _db_path(self) -> str:
        if self.db_path:
            return self.db_path
        if self.config and getattr(self.config, "db_path", ""):
            return self.config.db_path
        try:
            from ..core.paths import get_project_root
            legacy = get_project_root() / "orion_memoria.db"
            if legacy.exists():
                return str(legacy)
        except Exception:
            pass
        return "orion_memory.db"

    async def initialize(self) -> None:
        if self._initialized:
            return

        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        await self._create_tables()
        self._initialized = True

    async def _create_tables(self) -> None:
        cursor = self._conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at REAL NOT NULL
            )
        """)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_documents_created_at ON documents(created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at)")

        self._conn.commit()

    async def store(self, content: str, metadata: Dict[str, Any] = None) -> str:
        if not self._initialized:
            await self.initialize()

        doc_id = str(uuid.uuid4())
        now = time.time()
        metadata_json = json.dumps(metadata or {}, ensure_ascii=False)

        cursor = self._conn.cursor()
        cursor.execute("""
            INSERT INTO documents (id, content, metadata, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (doc_id, content, metadata_json, now, now))

        self._conn.commit()
        return doc_id

    async def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        if not self._initialized:
            await self.initialize()

        cursor = self._conn.cursor()
        query_terms = query.lower().split()
        results = []
        seen = set()

        for term in query_terms:
            if len(term) < 3:
                continue
            cursor.execute("""
                SELECT id, content, metadata, created_at
                FROM documents
                WHERE LOWER(content) LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (f"%{term}%", top_k))

            for row in cursor.fetchall():
                if row["id"] not in seen:
                    seen.add(row["id"])
                    results.append({
                        "id": row["id"],
                        "content": row["content"],
                        "metadata": json.loads(row["metadata"] or "{}"),
                        "score": 1.0,
                        "created_at": row["created_at"],
                    })

        return results[:top_k]

    async def delete(self, doc_id: str) -> bool:
        if not self._initialized:
            await self.initialize()
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        self._conn.commit()
        return cursor.rowcount > 0

    async def clear(self) -> bool:
        if not self._initialized:
            await self.initialize()
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM documents")
        cursor.execute("DELETE FROM messages")
        self._conn.commit()
        return True

    async def store_message(self, message: Message, session_id: str = "") -> str:
        if not self._initialized:
            await self.initialize()

        msg_id = str(uuid.uuid4())
        now = time.time()
        role = message.role.value if hasattr(message.role, "value") else str(message.role)
        metadata_json = json.dumps(message.metadata or {}, ensure_ascii=False)

        cursor = self._conn.cursor()
        cursor.execute("""
            INSERT INTO messages (id, session_id, role, content, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (msg_id, session_id, role, message.content or "", metadata_json, now))

        self._conn.commit()
        return msg_id

    async def get_messages(self, session_id: str = "", limit: int = 100) -> List[Dict[str, Any]]:
        if not self._initialized:
            await self.initialize()

        cursor = self._conn.cursor()
        if session_id:
            cursor.execute("""
                SELECT id, session_id, role, content, metadata, created_at
                FROM messages WHERE session_id = ?
                ORDER BY created_at DESC LIMIT ?
            """, (session_id, limit))
        else:
            cursor.execute("""
                SELECT id, session_id, role, content, metadata, created_at
                FROM messages ORDER BY created_at DESC LIMIT ?
            """, (limit,))

        return [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "role": row["role"],
                "content": row["content"],
                "metadata": json.loads(row["metadata"] or "{}"),
                "created_at": row["created_at"],
            }
            for row in cursor.fetchall()
        ]

    async def get_stats(self) -> Dict[str, Any]:
        if not self._initialized:
            await self.initialize()

        cursor = self._conn.cursor()
        cursor.execute("SELECT COUNT(*) as c FROM documents")
        doc_count = cursor.fetchone()["c"]
        cursor.execute("SELECT COUNT(*) as c FROM messages")
        msg_count = cursor.fetchone()["c"]

        return {
            "backend": self.name,
            "initialized": self._initialized,
            "documents": doc_count,
            "messages": msg_count,
            "db_path": self._db_path,
        }

    async def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
        self._initialized = False


__all__ = ["SQLiteMemory"]
