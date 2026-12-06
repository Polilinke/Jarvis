"""Full-duplex Gemini 4 Live voice conversations for Arcana."""
from __future__ import annotations

import asyncio
import threading
import array
import math
import sys

MODEL_NAME = "gemini-4-live"
SAMPLE_RATE_IN = 16000
SAMPLE_RATE_OUT = 24000
CHUNK_FRAMES = 1024


def run_live_session(client, stop_event: threading.Event, on_status, on_transcript, on_level=None, voice_name="Puck", voice_style="") -> None:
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
            client, stop_event, on_status, on_transcript, on_level or (lambda speaker, level: None),
            types, input_stream, output_stream, voice_name, voice_style,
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


async def _run_session(client, stop_event, on_status, on_transcript, on_level, types, input_stream, output_stream, voice_name, voice_style):
    config = {
        "response_modalities": ["AUDIO"],
        "thinking_config": {"thinking_level": "medium"},
        "speech_config": {
            "voice_config": {
                "prebuilt_voice_config": {"voice_name": voice_name}
            }
        },
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "system_instruction": (
            "You are Arcana, a helpful personal assistant speaking aloud. "
            "Be clear, natural, and concise. You can reason through difficult "
            "questions, but you cannot control the user's computer or access "
            "their files unless a tool explicitly gives you that ability. "
            f"{voice_style} Keep a steady, natural speaking style."
        ),
    }

    on_status("Connecting to Gemini 4 Live…")
    async with client.aio.live.connect(model=MODEL_NAME, config=config) as session:
        on_status("Gemini 4 Live connected. Speak naturally; audio is streaming.")
        receiver = asyncio.create_task(_receive(session, output_stream, on_transcript, on_level))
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
                    on_level("YOU", _rms_level(chunk))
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


def _rms_level(pcm):
    samples = array.array('h', pcm)
    if not samples: return 0.0
    if sys.byteorder != 'little': samples.byteswap()
    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    return min(1.0, rms / 9000.0)


async def _receive(session, output_stream, on_transcript, on_level):
    async for message in session.receive():
        server = message.server_content
        if not server:
            continue
        if server.input_transcription and server.input_transcription.text:
            on_transcript("YOU", server.input_transcription.text)
        if server.output_transcription and server.output_transcription.text:
            on_transcript("ARCANA", server.output_transcription.text)
        if server.model_turn:
            for part in server.model_turn.parts:
                if part.inline_data and part.inline_data.data:
                    audio_chunk = part.inline_data.data
                    on_level("ARCANA", _rms_level(audio_chunk))
                    await asyncio.to_thread(output_stream.write, audio_chunk)
