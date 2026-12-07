"""Gemini API adapter, isolated from the rest of the assistant."""

from __future__ import annotations

from google import genai

from memory.store import Memory


class GeminiProvider:
    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash-lite") -> None:
        self.client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        self.model_name = model_name
        self.fallback_models: list[str] = []
        self.routing_mode = "auto"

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
        fallbacks = [model for model in self.fallback_models if model and model != self.model_name]
        complex_request = (
            len(message) > 650
            or any(term in message.lower() for term in (
                "compare", "research", "analyse", "analyze", "reason",
                "step by step", "summarize", "summary", "debug", "plan"
            ))
        )
        if getattr(self, "routing_mode", "auto") == "auto" and complex_request:
            candidates = fallbacks + [self.model_name]
        else:
            candidates = [self.model_name] + fallbacks
        last_error: Exception | None = None
        for model in candidates:
            try:
                response = self.client.models.generate_content(
                    model=model,
                    contents=prompt,
                )
                text = (response.text or "").strip()
                if not text:
                    raise RuntimeError(f"{model} returned an empty response")
                self.model_name = model
                return text
            except Exception as exc:
                last_error = exc
        raise RuntimeError(
            "All configured Gemini models failed. Check model access, quota and connection. "
            + str(last_error)
        ) from last_error
