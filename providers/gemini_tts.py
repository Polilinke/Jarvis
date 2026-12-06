"""Natural, selectable Gemini text-to-speech voices for Arcana."""
from __future__ import annotations

import base64
import threading


VOICE_PROFILES = {
    "British Female": {
        "language_code": "en-GB",
        "accent": "British",
        "gender": "female",
        "live_voice": "Aoede",
        "live_style": "Use a warm, natural British English accent and a feminine-sounding voice.",
    },
    "British Male": {
        "language_code": "en-GB",
        "accent": "British",
        "gender": "male",
        "live_voice": "Charon",
        "live_style": "Use a clear, natural British English accent and a masculine-sounding voice.",
    },
    "Russian Female": {
        "language_code": "ru-RU",
        "accent": "Russian",
        "gender": "female",
        "live_voice": "Aoede",
        "live_style": "Use a natural Russian voice. When speaking English, use a light Russian accent.",
    },
    "Russian Male": {
        "language_code": "ru-RU",
        "accent": "Russian",
        "gender": "male",
        "live_voice": "Charon",
        "live_style": "Use a natural Russian voice. When speaking English, use a light Russian accent.",
    },
}

VOICE_STYLES = {
    "Natural": "natural, friendly conversation, clear pronunciation, relaxed medium pace",
    "Warm & relaxed": "warm, calm, relaxed conversation with gentle expression and clear pronunciation",
    "Bright & expressive": "friendly, expressive conversation with lively but natural emphasis",
}


class GeminiTTS:
    """Resolve a catalog voice by language/accent/gender and speak a reply."""

    def __init__(self, client):
        self.client = client
        self._voice_ids = {}
        self._lock = threading.Lock()

    def _find_voice(self, profile_name):
        profile = VOICE_PROFILES.get(profile_name, VOICE_PROFILES["British Female"])
        with self._lock:
            cached = self._voice_ids.get(profile_name)
        if cached:
            return cached

        attempts = (
            {
                "language_code": [profile["language_code"]],
                "accent": [profile["accent"]],
                "gender": [profile["gender"]],
                "contexts": ["Conversational"],
                "type_": ["prebuilt"],
                "page_size": 40,
            },
            {
                "language_code": [profile["language_code"]],
                "accent": [profile["accent"]],
                "gender": [profile["gender"]],
                "type_": ["prebuilt"],
                "page_size": 40,
            },
            {
                "language_code": [profile["language_code"]],
                "gender": [profile["gender"]],
                "type_": ["prebuilt"],
                "page_size": 40,
            },
        )
        for filters in attempts:
            try:
                result = self.client.voices.list(**filters)
                voices = getattr(result, "voices", None) or []
                if voices:
                    selected = voices[0]
                    voice_id = getattr(selected, "id", None) or getattr(selected, "display_name", None)
                    if voice_id:
                        with self._lock:
                            self._voice_ids[profile_name] = voice_id
                        return voice_id
            except Exception:
                continue

        # Catalog lookup can be unavailable on an older project or during an API
        # outage. Keep speech usable with a compatible built-in voice.
        fallback = "Kore" if profile["gender"] == "female" else "Charon"
        with self._lock:
            self._voice_ids[profile_name] = fallback
        return fallback

    def speak(self, text, profile_name="British Female", style_name="Natural"):
        text = (text or "").strip()
        if not text:
            return
        profile = VOICE_PROFILES.get(profile_name, VOICE_PROFILES["British Female"])
        voice_id = self._find_voice(profile_name)
        style = VOICE_STYLES.get(style_name, VOICE_STYLES["Natural"])
        accent_direction = (
            "Speak English with a contemporary British accent."
            if profile["accent"] == "British"
            else "Use natural Russian pronunciation; when the transcript is English, speak it with a light Russian accent."
        )
        interaction = self.client.interactions.create(
            model="gemini-3.8-flash-tts",
            input=[{
                "type": "user_input",
                "content": [{
                    "type": "text",
                    "text": text,
                    "annotations": [{
                        "type": "speech_metadata",
                        "style": f"{style}; {accent_direction}",
                    }],
                }],
            }],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice_id}]},
        )
        output = getattr(interaction, "output_audio", None)
        data = getattr(output, "data", None) if output else None
        if not data:
            raise RuntimeError("Gemini did not return voice audio.")
        audio_bytes = base64.b64decode(data) if isinstance(data, str) else bytes(data)
        import winsound
        winsound.PlaySound(audio_bytes, winsound.SND_MEMORY)
