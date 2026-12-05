"""Commands and prompt assembly for the assistant."""

from __future__ import annotations

from typing import TYPE_CHECKING

from memory.store import MemoryStore

if TYPE_CHECKING:
    from providers.gemini import GeminiProvider


HELP = """Commands:
  /remember <fact>       save a long-term note
  /memories [search]     list saved notes, optionally filtered
  /forget <number>       delete a note by its displayed number
  /clear                 clear short-term conversation context
  /help                  show this message
  /exit                  shut down

I also retain this conversation locally and automatically save clear personal
facts such as 'my name is...' or 'I prefer...'."""


class Jarvis:
    def __init__(self, provider: GeminiProvider, store: MemoryStore) -> None:
        self.provider = provider
        self.store = store

    def respond(self, message: str) -> tuple[str, bool]:
        command = message.strip()
        lower = command.lower()
        if lower in {"/exit", "exit", "quit"}:
            return "Shutting down.", True
        if lower == "/help":
            return HELP, False
        if lower == "/clear":
            self.store.clear_recent_history()
            return "Short-term conversation context cleared. Long-term memories are unchanged.", False
        if lower.startswith("/remember "):
            fact = command[len("/remember ") :].strip()
            if not fact:
                return "Tell me what you would like me to remember.", False
            self.store.remember(fact, source="user")
            return "I'll remember that.", False
        if lower.startswith("/memories"):
            query = command[len("/memories") :].strip()
            memories = self.store.search_memories(query, limit=20)
            if not memories:
                return "I don't have any matching long-term memories yet.", False
            return "\n".join(f"{item.id}. {item.content}" for item in memories), False
        if lower.startswith("/forget "):
            value = command[len("/forget ") :].strip()
            try:
                memory_id = int(value)
            except ValueError:
                return "Use the number shown by /memories, for example: /forget 3", False
            reply = "Forgot that memory." if self.store.forget(memory_id) else "I couldn't find that memory."
            return reply, False

        relevant_memories = self.store.search_memories(message, limit=8)
        recent_history = self.store.recent_history(limit=12)
        try:
            reply = self.provider.reply(message, recent_history, relevant_memories)
        except Exception:
            return "I couldn't reach Gemini. Check your connection and API key, then try again.", False

        self.store.add_message("user", message)
        self.store.add_message("assistant", reply)
        for fact in self._facts_to_remember(message):
            self.store.remember(fact, source="automatic")
        return reply, False

    @staticmethod
    def _facts_to_remember(message: str) -> list[str]:
        """Only save explicit, user-owned facts; avoid silently storing everything."""
        text = message.strip()
        markers = ("my name is ", "i am ", "i'm ", "i prefer ", "i like ", "i live in ")
        return [text] if text.lower().startswith(markers) and len(text) > 5 else []
