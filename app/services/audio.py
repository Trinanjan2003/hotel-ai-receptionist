"""Microphone capture and speaker playback for the local CLI.

`sounddevice`/`soundfile` are imported lazily so that --text mode and the test
suite work on machines without PortAudio installed.
"""
from __future__ import annotations

import io
import threading

from app.config import get_settings
from app.logging_config import get_logger

log = get_logger(__name__)


class AudioUnavailable(RuntimeError):
    """Raised when audio hardware/libraries aren't available."""


def _require_sounddevice():
    try:
        import sounddevice as sd  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        raise AudioUnavailable(
            "Voice mode needs `sounddevice` + `numpy` (and PortAudio). "
            "Install them, or run with --text. Original error: %s" % exc
        ) from exc
    return sd, np


def record_until_enter() -> bytes:
    """Record mono 16-bit PCM from the default mic until the user presses Enter.

    Returns raw PCM bytes at settings.sample_rate.
    """
    sd, np = _require_sounddevice()
    sample_rate = get_settings().sample_rate

    frames: list = []
    stop = threading.Event()

    def callback(indata, _frames, _time, status):  # noqa: ANN001
        if status:
            log.debug("mic status: %s", status)
        frames.append(indata.copy())

    print("🎙️  Recording… press Enter to stop.")
    with sd.InputStream(
        samplerate=sample_rate, channels=1, dtype="int16", callback=callback
    ):
        input()  # blocks until Enter
        stop.set()

    if not frames:
        return b""
    audio = np.concatenate(frames, axis=0)
    return audio.tobytes()


def play_wav_bytes(wav_bytes: bytes) -> None:
    """Play WAV audio through the default speaker (blocking)."""
    if not wav_bytes:
        return
    sd, np = _require_sounddevice()
    try:
        import soundfile as sf  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        raise AudioUnavailable("Playback needs `soundfile`.") from exc

    data, sample_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
    sd.play(data, sample_rate)
    sd.wait()
