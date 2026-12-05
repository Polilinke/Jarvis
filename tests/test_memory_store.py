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
