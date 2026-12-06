"""Gemini API adapter, isolated from the rest of the assistant."""

from __future__ import annotations

from google import genai

from memory.store import Memory


class GeminiProvider:
    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash-lite") -> None:
        self.client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        self.model_name = model_name

    def reply(
        self,
        message: str,
        history: list[tuple[str, str]],
        memories: list[Memory],
    ) -> str:
        memory_text = "\n".join(f"- {memory.content}" for memory in memories) or "(none)"
        history_text = "\n".join(f"{role.title()}: {content}" for role, content in history) or "(none)"
        response_style = getattr(self, "response_style", "Balanced")
        prompt = f"""You are Arcana, a helpful personal assistant.
Follow this response style preference: {response_style}.
Use the supplied local memories only when relevant. Do not claim to remember
anything that is not in them. You do not have abilities to access the user's
computer, files, or internet unless they explicitly give you tool results.

Relevant long-term memories:
{memory_text}

Recent conversation:
{history_text}

User: {message}
Arcana:"""
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
        )
        return (response.text or "I didn't receive a usable response.").strip()
