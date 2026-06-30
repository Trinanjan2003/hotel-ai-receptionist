"""Provider protocols shared by all backends."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class ToolCall:
    """A normalized tool/function call requested by the model."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMTurn:
    """One assistant turn: free text and/or tool calls.

    `assistant_message` is the provider-native message dict to append back to the
    history before sending tool results, so the conversation stays well-formed for
    that backend.
    """

    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    assistant_message: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class LLMProvider(Protocol):
    def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> str:
        """Return the assistant reply text for a list of {role, content} messages."""
        ...

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict] | None,
        max_tokens: int,
        temperature: float,
    ) -> LLMTurn:
        """Like chat(), but may return tool calls when `tools` are supplied."""
        ...

    def format_tool_result(self, call: ToolCall, content: str) -> dict[str, Any]:
        """Build the backend-native message carrying a tool's result."""
        ...


@runtime_checkable
class STTProvider(Protocol):
    def transcribe(self, wav_bytes: bytes) -> str:
        """Transcribe WAV audio bytes to text (empty string on failure)."""
        ...


@runtime_checkable
class TTSProvider(Protocol):
    def synthesize(self, text: str) -> bytes:
        """Return WAV-encoded speech for text (empty bytes on failure)."""
        ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input text."""
        ...

    @property
    def name(self) -> str:
        """Stable identifier used to key the vector collection."""
        ...
