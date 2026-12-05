"""JARVIS: a small terminal assistant with local persistent memory."""
from __future__ import annotations
import os
from dotenv import load_dotenv
from brain.assistant import Jarvis
from memory.store import MemoryStore
from providers.gemini import GeminiProvider
def main() -> None:
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("JARVIS: GEMINI_API_KEY is missing. Add it to .env before starting.")
        return
    store = MemoryStore("data/jarvis.db")
    assistant = Jarvis(GeminiProvider(api_key), store)
    print("JARVIS is online. Type /help for commands, or /exit to shut down.")
    try:
        while True:
            try:
                message = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nJARVIS: Shutting down.")
                break
            if not message:
                continue
            reply, should_exit = assistant.respond(message)
            print(f"JARVIS: {reply}")
            if should_exit:
                break
    finally:
        store.close()
if __name__ == "__main__":
    main()