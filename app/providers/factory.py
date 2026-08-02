"""Select concrete providers from settings. The only place backends are chosen."""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.providers.base import EmbeddingProvider, LLMProvider, STTProvider, TTSProvider


@lru_cache
def get_llm() -> LLMProvider:
    if get_settings().llm_backend == "openai":
        from app.providers.openai_provider import OpenAILLM

        return OpenAILLM()
    from app.providers.local import OllamaLLM

    return OllamaLLM()


@lru_cache
def get_stt() -> STTProvider:
    if get_settings().stt_backend == "openai":
        from app.providers.openai_provider import OpenAISTT

        return OpenAISTT()
    from app.providers.local import FasterWhisperSTT

    return FasterWhisperSTT()


@lru_cache
def get_tts() -> TTSProvider:
    if get_settings().tts_backend == "openai":
        from app.providers.openai_provider import OpenAITTS

        return OpenAITTS()
    from app.providers.local import Pyttsx3TTS

    return Pyttsx3TTS()


@lru_cache
def get_embeddings() -> EmbeddingProvider:
    if get_settings().embed_backend == "openai":
        from app.providers.openai_provider import OpenAIEmbeddings

        return OpenAIEmbeddings()
    from app.providers.local import SentenceTransformerEmbeddings

    return SentenceTransformerEmbeddings()
