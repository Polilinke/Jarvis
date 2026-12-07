"""SQLite storage for conversations and long-term memories."""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path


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
        with self._lock:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL DEFAULT 'New chat',
                    folder TEXT NOT NULL DEFAULT 'General',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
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
            conversation_columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(conversations)")}
            if "folder" not in conversation_columns:
                self.connection.execute("ALTER TABLE conversations ADD COLUMN folder TEXT NOT NULL DEFAULT 'General'")
            columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(messages)")}
            if "conversation_id" not in columns:
                self.connection.execute("ALTER TABLE messages ADD COLUMN conversation_id INTEGER")
            self.connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, id)"
            )
            # Preserve messages created by older Arcana versions in a single
            # archived conversation instead of discarding the user's history.
            legacy = self.connection.execute(
                "SELECT COUNT(*) AS count FROM messages WHERE conversation_id IS NULL"
            ).fetchone()["count"]
            if legacy:
                row = self.connection.execute(
                    "SELECT id FROM conversations ORDER BY id LIMIT 1"
                ).fetchone()
                if row:
                    legacy_id = row["id"]
                else:
                    cursor = self.connection.execute(
                        "INSERT INTO conversations(title) VALUES ('Previous conversation')"
                    )
                    legacy_id = cursor.lastrowid
                self.connection.execute(
                    "UPDATE messages SET conversation_id = ? WHERE conversation_id IS NULL",
                    (legacy_id,),
                )
            self.connection.commit()

    def close(self) -> None:
        with self._lock:
            self.connection.close()

    def create_conversation(self, title: str = "New chat") -> int:
        with self._lock:
            cursor = self.connection.execute(
                "INSERT INTO conversations(title) VALUES (?)", (title[:80] or "New chat",)
            )
            self.connection.commit()
            return int(cursor.lastrowid)

    def list_conversations(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self.connection.execute(
                """SELECT c.id, c.title, c.folder, c.created_at, c.updated_at,
                          (SELECT content FROM messages m WHERE m.conversation_id=c.id
                           AND m.role='user' ORDER BY m.id LIMIT 1) AS preview
                   FROM conversations c ORDER BY c.updated_at DESC, c.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def conversation_exists(self, conversation_id: int) -> bool:
        with self._lock:
            row = self.connection.execute(
                "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
        return row is not None

    def delete_conversation(self, conversation_id: int) -> bool:
        with self._lock:
            self.connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            cursor = self.connection.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            self.connection.commit()
        return cursor.rowcount > 0

    def rename_conversation(self, conversation_id: int, title: str) -> bool:
        with self._lock:
            cursor = self.connection.execute(
                "UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (title.strip()[:80] or "New chat", conversation_id),
            )
            self.connection.commit()
        return cursor.rowcount > 0
    def move_conversation(self, conversation_id: int, folder: str) -> bool:
        with self._lock:
            cursor = self.connection.execute(
                "UPDATE conversations SET folder = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (folder.strip()[:40] or "General", conversation_id),
            )
            self.connection.commit()
        return cursor.rowcount > 0

    def add_message(self, role: str, content: str, conversation_id: int | None = None) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT INTO messages(role, content, conversation_id) VALUES (?, ?, ?)",
                (role, content, conversation_id),
            )
            if conversation_id is not None:
                self.connection.execute(
                    "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (conversation_id,),
                )
                if role == "user":
                    self.connection.execute(
                        """UPDATE conversations SET title = CASE
                           WHEN title = 'New chat' THEN ? ELSE title END WHERE id = ?""",
                        (content.strip()[:60] or "New chat", conversation_id),
                    )
            self.connection.commit()

    def recent_history(self, limit: int, conversation_id: int | None = None) -> list[tuple[str, str]]:
        with self._lock:
            if conversation_id is None:
                rows = self.connection.execute(
                    """SELECT role, content FROM
                       (SELECT role, content, id FROM messages ORDER BY id DESC LIMIT ?)
                       ORDER BY id""", (limit,)
                ).fetchall()
            else:
                rows = self.connection.execute(
                    """SELECT role, content FROM
                       (SELECT role, content, id FROM messages
                        WHERE conversation_id = ? ORDER BY id DESC LIMIT ?)
                       ORDER BY id""", (conversation_id, limit)
                ).fetchall()
        return [(row["role"], row["content"]) for row in rows]

    def clear_recent_history(self, conversation_id: int | None = None) -> None:
        with self._lock:
            if conversation_id is None:
                self.connection.execute("DELETE FROM messages")
            else:
                self.connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            self.connection.commit()

    def remember(self, content: str, source: str) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT OR IGNORE INTO memories(content, source) VALUES (?, ?)", (content, source)
            )
            self.connection.commit()

    def update_memory(self, memory_id: int, content: str) -> bool:
        with self._lock:
            cursor = self.connection.execute(
                "UPDATE memories SET content = ? WHERE id = ?",
                (content.strip()[:1000], memory_id),
            )
            self.connection.commit()
        return cursor.rowcount > 0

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
        """Rank relevant saved facts by phrase, token and partial-word matches."""
        stop_words = {"the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "had", "you", "your", "about", "what", "when", "where", "how"}
        terms = [term.lower().strip(".,!?;:'\"()[]{}") for term in query.split()]
        terms = [term for term in terms if len(term) > 2 and term not in stop_words]
        normalized_query = " ".join(terms)
        with self._lock:
            rows = self.connection.execute(
                "SELECT id, content FROM memories ORDER BY id DESC"
            ).fetchall()
        scored: list[tuple[float, Memory]] = []
        for row in rows:
            content = row["content"]
            lowered = content.lower()
            words = {word.strip(".,!?;:'\"()[]{}") for word in lowered.split()}
            score = 0.0
            if normalized_query and normalized_query in lowered:
                score += 5.0
            for term in terms:
                if term in lowered:
                    score += 2.0
                elif any(word.startswith(term) or term.startswith(word) for word in words if len(word) > 2):
                    score += 0.8
            if not terms:
                score = 1.0
            if score > 0:
                scored.append((score, Memory(row["id"], content)))
        scored.sort(key=lambda pair: (pair[0], pair[1].id), reverse=True)
        return [memory for _, memory in scored[:max(0, limit)]]
