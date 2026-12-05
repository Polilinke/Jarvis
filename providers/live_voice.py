"""Full-duplex Gemini 4 Live voice conversations for JARVIS."""
from __future__ import annotations

import asyncio
import threading

MODEL_NAME = "gemini-4-live"
SAMPLE_RATE_IN = 16000
SAMPLE_RATE_OUT = 24000
CHUNK_FRAMES = 1024


def run_live_session(client, stop_event: threading.Event, on_status, on_transcript) -> None:
    """Stream microphone audio to Gemini Live and play its audio replies."""
    try:
        import pyaudio
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "Live voice dependencies are missing. Reinstall the project requirements."
        ) from exc

    audio = pyaudio.PyAudio()
    input_stream = None
    output_stream = None
    try:
        input_stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE_IN,
            input=True,
            frames_per_buffer=CHUNK_FRAMES,
        )
        output_stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE_OUT,
            output=True,
            frames_per_buffer=CHUNK_FRAMES,
        )
        asyncio.run(_run_session(
            client, stop_event, on_status, on_transcript,
            types, input_stream, output_stream,
        ))
    finally:
        for stream in (input_stream, output_stream):
            if stream is not None:
                try:
                    if stream.is_active():
                        stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
        audio.terminate()


async def _run_session(client, stop_event, on_status, on_transcript, types, input_stream, output_stream):
    config = {
        "response_modalities": ["AUDIO"],
        "thinking_config": {"thinking_level": "medium"},
        "speech_config": {
            "voice_config": {
                "prebuilt_voice_config": {"voice_name": "Puck"}
            }
        },
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "system_instruction": (
            "You are J.A.R.V.I.S., a helpful personal assistant speaking aloud. "
            "Be clear, natural, and concise. You can reason through difficult "
            "questions, but you cannot control the user's computer or access "
            "their files unless a tool explicitly gives you that ability."
        ),
    }

    on_status("Connecting to Gemini 4 Live…")
    async with client.aio.live.connect(model=MODEL_NAME, config=config) as session:
        on_status("Gemini 4 Live connected. Speak naturally; audio is streaming.")
        receiver = asyncio.create_task(_receive(session, output_stream, on_transcript))
        try:
            while not stop_event.is_set():
                if receiver.done():
                    await receiver
                    break
                chunk = await asyncio.to_thread(
                    input_stream.read,
                    CHUNK_FRAMES,
                    exception_on_overflow=False,
                )
                if chunk:
                    await session.send_realtime_input(
                        audio=types.Blob(
                            data=chunk,
                            mime_type=f"audio/pcm;rate={SAMPLE_RATE_IN}",
                        )
                    )
            await session.send_realtime_input(audio_stream_end=True)
            try:
                await asyncio.wait_for(asyncio.shield(receiver), timeout=2.5)
            except asyncio.TimeoutError:
                pass
        finally:
            if not receiver.done():
                receiver.cancel()
            await asyncio.gather(receiver, return_exceptions=True)


async def _receive(session, output_stream, on_transcript):
    async for message in session.receive():
        server = message.server_content
        if not server:
            continue
        if server.input_transcription and server.input_transcription.text:
            on_transcript("YOU", server.input_transcription.text)
        if server.output_transcription and server.output_transcription.text:
            on_transcript("JARVIS", server.output_transcription.text)
        if server.model_turn:
            for part in server.model_turn.parts:
                if part.inline_data and part.inline_data.data:
                    await asyncio.to_thread(output_stream.write, part.inline_data.data)
