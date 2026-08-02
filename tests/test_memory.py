"""Tests for rolling conversation memory."""
from __future__ import annotations

from app.services.memory import ConversationMemory


def test_rolls_off_old_turns():
    mem = ConversationMemory(max_turns=2)  # keeps 4 messages
    for i in range(5):
        mem.add_user(f"u{i}")
        mem.add_assistant(f"a{i}")
    msgs = mem.as_openai_messages()
    assert len(msgs) == 4
    # Oldest turns dropped; newest retained.
    assert msgs[-1]["content"] == "a4"
    assert msgs[0]["content"] == "u3"


def test_last_user():
    mem = ConversationMemory()
    mem.add_user("hello")
    mem.add_assistant("hi")
    mem.add_user("pool hours?")
    assert mem.last_user() == "pool hours?"
