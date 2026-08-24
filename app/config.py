"""Central configuration, loaded from environment / .env file.

The system is backend-pluggable. By default every layer uses a FREE, LOCAL,
unlimited-use model (no API key, no per-call cost):

    LLM        -> Ollama (default model llama3.2:3b)        runs on CPU laptops
    STT        -> faster-whisper (default size "base")      runs locally
    TTS        -> pyttsx3 (OS speech engine; SAPI5 on Win)  runs locally
    Embeddings -> sentence-transformers (all-MiniLM-L6-v2)  runs locally

Set any *_BACKEND to "openai" to use OpenAI for that layer instead (needs
OPENAI_API_KEY). Mixing is allowed, e.g. local LLM + openai STT.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = parent of the `app` package directory.
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


class Settings(BaseSettings):
    """Runtime settings. Values come from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Backend selection: "local" (free/offline) or "openai" ---
    llm_backend: str = Field(default="local", alias="LLM_BACKEND")
    stt_backend: str = Field(default="local", alias="STT_BACKEND")
    tts_backend: str = Field(default="local", alias="TTS_BACKEND")
    embed_backend: str = Field(default="local", alias="EMBED_BACKEND")

    # --- Local models (free, run on-device) ---
    ollama_host: str = Field(default="", alias="OLLAMA_HOST")  # "" => localhost:11434
    ollama_model: str = Field(default="llama3.2:3b", alias="OLLAMA_MODEL")
    whisper_model: str = Field(default="base", alias="WHISPER_MODEL")  # faster-whisper size
    local_embed_model: str = Field(default="all-MiniLM-L6-v2", alias="LOCAL_EMBED_MODEL")

    # --- OpenAI (only used when a *_BACKEND is "openai") ---
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_llm_model: str = Field(default="gpt-4o", alias="OPENAI_LLM_MODEL")
    openai_stt_model: str = Field(default="whisper-1", alias="OPENAI_STT_MODEL")
    openai_tts_model: str = Field(default="gpt-4o-mini-tts", alias="OPENAI_TTS_MODEL")
    openai_tts_voice: str = Field(default="alloy", alias="OPENAI_TTS_VOICE")
    openai_embed_model: str = Field(default="text-embedding-3-small", alias="OPENAI_EMBED_MODEL")

    # --- Email (SMTP) ---
    smtp_host: str = Field(default="smtp.gmail.com", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    email_from: str = Field(default="", alias="EMAIL_FROM")

    # --- Storage ---
    chroma_dir: str = Field(default="./.chroma", alias="CHROMA_DIR")

    # Reservation store: "json" (free default, no DB) or "postgres".
    reservation_backend: str = Field(default="json", alias="RESERVATION_BACKEND")
    database_url: str = Field(
        default="postgresql+psycopg://hotel:hotel@localhost:5432/hotel",
        alias="DATABASE_URL",
    )

    # --- Behaviour ---
    enable_metrics: bool = Field(default=False, alias="ENABLE_METRICS")
    max_history_turns: int = Field(default=8, alias="MAX_HISTORY_TURNS")
    llm_max_tokens: int = Field(default=220, alias="LLM_MAX_TOKENS")
    hotel_name: str = Field(default="ABC Hotel", alias="HOTEL_NAME")

    # --- Audio / retrieval ---
    sample_rate: int = 16_000
    retrieval_k: int = 5

    @property
    def collection_name(self) -> str:
        # Embedding dimensions differ between backends, so the local and OpenAI
        # vector stores must live in separate collections.
        return f"abc_hotel_kb_{self.embed_backend}"

    @property
    def uses_openai(self) -> bool:
        return "openai" in {
            self.llm_backend, self.stt_backend, self.tts_backend, self.embed_backend
        }

    def require_api_key(self) -> str:
        if not self.openai_api_key:
            raise RuntimeError(
                "A backend is set to 'openai' but OPENAI_API_KEY is not set. "
                "Either add the key to .env, or keep the default local backends."
            )
        return self.openai_api_key


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
