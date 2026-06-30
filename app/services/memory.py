"""Rolling conversation memory.

Keeps the last N turns so the LLM has context without unbounded token growth.
A "turn" is one user message + one assistant message.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class Message:
    role: str  # "user" | "assistant"
    content: str


class ConversationMemory:
    def __init__(self, max_turns: int = 8) -> None:
        # max_turns turns => 2*max_turns messages.
        self._messages: deque[Message] = deque(maxlen=max_turns * 2)

    def add_user(self, content: str) -> None:
        self._messages.append(Message("user", content))

    def add_assistant(self, content: str) -> None:
        self._messages.append(Message("assistant", content))

    def as_openai_messages(self) -> list[dict[str, str]]:
        return [{"role": m.role, "content": m.content} for m in self._messages]

    def last_user(self) -> str | None:
        for m in reversed(self._messages):
            if m.role == "user":
                return m.content
        return None

    def clear(self) -> None:
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)
