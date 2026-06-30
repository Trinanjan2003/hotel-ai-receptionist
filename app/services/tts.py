"""Text-to-Speech facade. Delegates to the configured TTS provider.

Returns WAV bytes for uniform local playback / HTTP streaming.
"""
from __future__ import annotations

from app.providers.factory import get_tts


def synthesize(text: str) -> bytes:
    """Return WAV-encoded speech for `text`. Empty bytes on failure."""
    return get_tts().synthesize(text)
