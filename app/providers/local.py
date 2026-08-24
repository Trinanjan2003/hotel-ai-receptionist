"""Free, local, unlimited-use providers. No API key, no per-call cost.

All heavy imports are lazy so that:
  * installing only what you use is enough, and
  * the pure-logic test suite runs without these packages.

Backends:
  LLM        -> Ollama HTTP API (model from settings, default llama3.2:3b)
  STT        -> faster-whisper
  TTS        -> pyttsx3 (Windows SAPI5 / macOS NSSpeech / Linux espeak)
  Embeddings -> sentence-transformers (all-MiniLM-L6-v2)
"""
from __future__ import annotations

import io
import wave

import json

from app.config import get_settings
from app.logging_config import get_logger
from app.providers.base import LLMTurn, ToolCall

log = get_logger(__name__)


# --------------------------------------------------------------------------- LLM
class OllamaLLM:
    """Chat via a locally running Ollama server (https://ollama.com)."""

    def __init__(self) -> None:
        s = get_settings()
        self._model = s.ollama_model
        self._host = s.ollama_host or "http://localhost:11434"

    # def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> str:
    #     import httpx  # noqa: PLC0415 (lazy)

    #     try:
    #         resp = httpx.post(
    #             f"{self._host}/api/chat",
    #             json={
    #                 "model": self._model,
    #                 "messages": messages,
    #                 "stream": False,
    #                 "options": {"temperature": temperature, "num_predict": max_tokens},
    #             },
    #             timeout=120.0,
    #         )
    #         resp.raise_for_status()
    #         return (resp.json().get("message", {}).get("content") or "").strip()
    #     except Exception:  # noqa: BLE001
    #         log.exception("Ollama chat failed (is `ollama serve` running and the model pulled?)")
    #         return (
    #             "I'm sorry, I'm having trouble right now. Let me connect you with a "
    #             "member of our team."
    #         )

    def chat(
    self,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float,
) -> str:
        import httpx  # noqa: PLC0415 (lazy)

        try:
            payload = {
                "model": self._model,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }

            resp = httpx.post(
                f"{self._host}/api/chat",
                json=payload,
                timeout=180.0,
            )
            resp.raise_for_status()

            data = resp.json()
            message = data.get("message", {}) or {}
            reply = (message.get("content") or "").strip()

            if not reply:
                log.warning("Ollama returned empty content: %s", data)
                reply = (
                    "I'm sorry, I couldn't generate a response. "
                    "Could you please repeat that?"
                )

            return reply

        except Exception:
            log.exception(
                "Ollama chat failed (is `ollama serve` running and the model pulled?)"
            )
            return (
                "I'm sorry, I'm having trouble right now. "
                "Let me connect you with a member of our team."
            )

    def complete(self, messages, *, tools=None, max_tokens, temperature) -> LLMTurn:
        import httpx  # noqa: PLC0415

        # payload: dict = {
        #     "model": self._model,
        #     "messages": messages,
        #     "stream": False,
        #     "options": {"temperature": temperature, "num_predict": max_tokens},
        # }

        payload = {
                    "model": self._model,
                    "messages": messages,
                    "stream": False,

                    # Disable thinking mode here too
                    "think": False,

                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                }

        if tools:
            payload["tools"] = tools
        try:
            resp = httpx.post(f"{self._host}/api/chat", json=payload, timeout=120.0)
            resp.raise_for_status()
            msg = resp.json().get("message", {}) or {}
            calls: list[ToolCall] = []
            for i, tc in enumerate(msg.get("tool_calls") or []):
                fn = tc.get("function", {})
                args = fn.get("arguments", {})
                if isinstance(args, str):  # some builds return a JSON string
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                calls.append(ToolCall(id=str(tc.get("id", i)), name=fn.get("name", ""), arguments=args))
            return LLMTurn(
                content=(msg.get("content") or "").strip(),
                tool_calls=calls,
                assistant_message=msg,
            )
        except Exception:  # noqa: BLE001
            log.exception("Ollama complete failed")
            return LLMTurn(content="", tool_calls=[], assistant_message={})

    def format_tool_result(self, call: ToolCall, content: str) -> dict:
        # Ollama expects a role:"tool" message with the tool name.
        return {"role": "tool", "name": call.name, "content": content}


# --------------------------------------------------------------------------- STT
class FasterWhisperSTT:
    """Local Whisper via faster-whisper. Model is loaded once and cached."""

    _model = None  # class-level cache (the model is large)

    def __init__(self) -> None:
        self._size = get_settings().whisper_model

    def _ensure_model(self):
        if FasterWhisperSTT._model is None:
            from faster_whisper import WhisperModel  # noqa: PLC0415

            log.info("Loading faster-whisper model '%s' (first run downloads it)…", self._size)
            FasterWhisperSTT._model = WhisperModel(
                self._size, device="cpu", compute_type="int8"
            )
        return FasterWhisperSTT._model

    def transcribe(self, wav_bytes: bytes) -> str:
        try:
            model = self._ensure_model()
            segments, _info = model.transcribe(io.BytesIO(wav_bytes), beam_size=1)
            text = " ".join(seg.text for seg in segments).strip()
            log.info("STT (local) transcribed %d chars", len(text))
            return text
        except Exception:  # noqa: BLE001
            log.exception("Local STT failed")
            return ""


# --------------------------------------------------------------------------- TTS
class Pyttsx3TTS:
    """Offline TTS using the operating system's speech engine.

    pyttsx3 writes to a file; we read it back as WAV bytes for uniform handling.
    """

    def synthesize(self, text: str) -> bytes:
        import os  # noqa: PLC0415
        import tempfile  # noqa: PLC0415

        try:
            import pyttsx3  # noqa: PLC0415

            engine = pyttsx3.init()
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp.close()
            # engine.save_to_file(text, tmp.name)
            if not text or not text.strip():
                    return b""

            engine.save_to_file(text.strip(), tmp.name)
            engine.runAndWait()
            with open(tmp.name, "rb") as f:
                data = f.read()
            os.unlink(tmp.name)
            log.info("TTS (local) synthesized %d bytes", len(data))
            return data
        except Exception:  # noqa: BLE001
            log.exception("Local TTS failed")
            return b""


# -------------------------------------------------------------------- Embeddings
class SentenceTransformerEmbeddings:
    """Local embeddings via sentence-transformers (downloaded once, then offline)."""

    _model = None

    def __init__(self) -> None:
        self._model_name = get_settings().local_embed_model

    def _ensure_model(self):
        if SentenceTransformerEmbeddings._model is None:
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            log.info("Loading embedding model '%s' (first run downloads it)…", self._model_name)
            SentenceTransformerEmbeddings._model = SentenceTransformer(self._model_name)
        return SentenceTransformerEmbeddings._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._ensure_model()
        vecs = model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vecs]

    @property
    def name(self) -> str:
        return f"local:{self._model_name}"


# --------------------------------------------------------------- audio utilities
def pcm16_to_wav_bytes(pcm: bytes, sample_rate: int, channels: int = 1) -> bytes:
    """Wrap raw 16-bit PCM samples in a WAV container (backend-independent)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()
