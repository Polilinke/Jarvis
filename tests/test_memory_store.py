import tempfile
import unittest
from pathlib import Path

from memory.store import MemoryStore


class MemoryStoreTests(unittest.TestCase):
    def test_memory_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(str(Path(directory) / "jarvis.db"))
            try:
                store.remember("I prefer tea", source="user")
                memories = store.search_memories("prefer", limit=10)

                self.assertEqual(len(memories), 1)
                self.assertEqual(memories[0].content, "I prefer tea")
                self.assertTrue(store.forget(memories[0].id))
                self.assertEqual(store.search_memories("", limit=10), [])
            finally:
                store.close()

    def test_memory_can_be_edited_and_retrieved_by_relevance(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(str(Path(directory) / "jarvis.db"))
            try:
                store.remember("I prefer studying biology in the morning", source="user")
                store.remember("I enjoy playing badminton", source="user")
                memory = store.search_memories("biology study", limit=1)[0]
                self.assertIn("biology", memory.content)
                self.assertTrue(store.update_memory(memory.id, "I prefer neuroscience and biology"))
                updated = store.search_memories("neuroscience", limit=1)
                self.assertEqual(updated[0].content, "I prefer neuroscience and biology")
            finally:
                store.close()

    def test_conversations_keep_separate_histories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(str(Path(directory) / "jarvis.db"))
            try:
                first = store.create_conversation()
                second = store.create_conversation()
                store.add_message("user", "First chat", first)
                store.add_message("assistant", "First reply", first)
                store.add_message("user", "Second chat", second)

                self.assertEqual(
                    store.recent_history(10, first),
                    [("user", "First chat"), ("assistant", "First reply")],
                )
                self.assertEqual(store.recent_history(10, second), [("user", "Second chat")])
                self.assertEqual(len(store.list_conversations()), 2)
                self.assertTrue(store.move_conversation(second, "School"))
                self.assertEqual(next(item for item in store.list_conversations() if item["id"] == second)["folder"], "School")
                self.assertTrue(store.delete_conversation(first))
                self.assertEqual(store.recent_history(10, first), [])
            finally:
                store.close()

    def test_legacy_messages_are_migrated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "jarvis.db"
            import sqlite3
            connection = sqlite3.connect(database)
            connection.execute(
                "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "role TEXT NOT NULL, content TEXT NOT NULL, "
                "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            connection.execute("INSERT INTO messages(role, content) VALUES ('user', 'Old message')")
            connection.commit()
            connection.close()

            store = MemoryStore(str(database))
            try:
                conversations = store.list_conversations()
                self.assertEqual(len(conversations), 1)
                self.assertEqual(conversations[0]["title"], "Previous conversation")
                self.assertEqual(
                    store.recent_history(10, conversations[0]["id"]),
                    [("user", "Old message")],
                )
            finally:
                store.close()
