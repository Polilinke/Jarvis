"""SQLite storage. Memory remains on this machine in data/jarvis.db."""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Memory:
    id: int
    content: str


class MemoryStore:
    def __init__(self, path: str) -> None:
        db_path = Path(path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        self.connection.commit()

    def close(self) -> None:
        with self._lock:
            self.connection.close()

    def add_message(self, role: str, content: str) -> None:
        with self._lock:
            self.connection.execute("INSERT INTO messages(role, content) VALUES (?, ?)", (role, content))
            self.connection.commit()

    def recent_history(self, limit: int) -> list[tuple[str, str]]:
        with self._lock:
            rows = self.connection.execute(
                "SELECT role, content FROM (SELECT role, content, id FROM messages ORDER BY id DESC LIMIT ?) ORDER BY id",
                (limit,),
            ).fetchall()
        return [(row["role"], row["content"]) for row in rows]

    def clear_recent_history(self) -> None:
        with self._lock:
            self.connection.execute("DELETE FROM messages")
            self.connection.commit()

    def remember(self, content: str, source: str) -> None:
        with self._lock:
            self.connection.execute("INSERT OR IGNORE INTO memories(content, source) VALUES (?, ?)", (content, source))
            self.connection.commit()

    def forget(self, memory_id: int) -> bool:
        with self._lock:
            cursor = self.connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            self.connection.commit()
            return cursor.rowcount > 0

    def count_memories(self) -> int:
        with self._lock:
            row = self.connection.execute("SELECT COUNT(*) AS c FROM memories").fetchone()
        return int(row["c"])

    def count_messages(self) -> int:
        with self._lock:
            row = self.connection.execute("SELECT COUNT(*) AS c FROM messages").fetchone()
        return int(row["c"])

    def search_memories(self, query: str, limit: int) -> list[Memory]:
        # SQLite FTS is intentionally avoided so this stays dependency-free.
        terms = [term.lower() for term in query.split() if len(term) > 2]
        with self._lock:
            rows = self.connection.execute("SELECT id, content FROM memories ORDER BY id DESC").fetchall()
        scored: list[tuple[int, Memory]] = []
        for row in rows:
            content = row["content"]
            score = sum(term in content.lower() for term in terms)
            if not query or score:
                scored.append((score, Memory(row["id"], content)))
        scored.sort(key=lambda pair: (pair[0], pair[1].id), reverse=True)
        return [memory for _, memory in scored[:limit]]
