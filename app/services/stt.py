"""Speech-to-Text facade. Delegates to the configured STT provider."""
from __future__ import annotations

from app.providers.factory import get_stt
from app.providers.local import pcm16_to_wav_bytes  # re-exported for callers

__all__ = ["transcribe_wav_bytes", "pcm16_to_wav_bytes"]


def transcribe_wav_bytes(wav_bytes: bytes) -> str:
    """Transcribe in-memory WAV audio. Returns recognized text (possibly empty)."""
    return get_stt().transcribe(wav_bytes)
