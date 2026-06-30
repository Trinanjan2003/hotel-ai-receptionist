"""OpenAI-backed providers. Only used when a *_BACKEND is set to "openai".

Kept as an optional, higher-quality fallback. Requires OPENAI_API_KEY and the
`openai` package. All imports are lazy so the default local path never needs it.
"""
from __future__ import annotations

import io
import json
from functools import lru_cache

from app.config import get_settings
from app.logging_config import get_logger
from app.providers.base import LLMTurn, ToolCall

log = get_logger(__name__)


@lru_cache
def _client():
    from openai import OpenAI  # noqa: PLC0415

    return OpenAI(api_key=get_settings().require_api_key())


class OpenAILLM:
    def __init__(self) -> None:
        self._model = get_settings().openai_llm_model

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> str:
        try:
            resp = _client().chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception:  # noqa: BLE001
            log.exception("OpenAI LLM failed")
            return (
                "I'm sorry, I'm having trouble right now. Let me connect you with a "
                "member of our team."
            )

    def complete(self, messages, *, tools=None, max_tokens, temperature) -> LLMTurn:
        try:
            kwargs: dict = {
                "model": self._model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"
            resp = _client().chat.completions.create(**kwargs)
            msg = resp.choices[0].message
            calls: list[ToolCall] = []
            for tc in msg.tool_calls or []:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
            # Preserve the exact assistant message for the follow-up request.
            assistant_message = msg.model_dump(exclude_none=True)
            return LLMTurn(
                content=(msg.content or "").strip(),
                tool_calls=calls,
                assistant_message=assistant_message,
            )
        except Exception:  # noqa: BLE001
            log.exception("OpenAI complete failed")
            return LLMTurn(content="", tool_calls=[], assistant_message={})

    def format_tool_result(self, call: ToolCall, content: str) -> dict:
        return {"role": "tool", "tool_call_id": call.id, "content": content}


class OpenAISTT:
    def __init__(self) -> None:
        self._model = get_settings().openai_stt_model

    def transcribe(self, wav_bytes: bytes) -> str:
        try:
            buf = io.BytesIO(wav_bytes)
            buf.name = "audio.wav"
            resp = _client().audio.transcriptions.create(model=self._model, file=buf)
            return (resp.text or "").strip()
        except Exception:  # noqa: BLE001
            log.exception("OpenAI STT failed")
            return ""


class OpenAITTS:
    def __init__(self) -> None:
        s = get_settings()
        self._model = s.openai_tts_model
        self._voice = s.openai_tts_voice

    def synthesize(self, text: str) -> bytes:
        try:
            resp = _client().audio.speech.create(
                model=self._model, voice=self._voice, input=text, response_format="wav"
            )
            return resp.read()
        except Exception:  # noqa: BLE001
            log.exception("OpenAI TTS failed")
            return b""


class OpenAIEmbeddings:
    def __init__(self) -> None:
        self._model = get_settings().openai_embed_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = _client().embeddings.create(model=self._model, input=texts)
        return [d.embedding for d in resp.data]

    @property
    def name(self) -> str:
        return f"openai:{self._model}"
