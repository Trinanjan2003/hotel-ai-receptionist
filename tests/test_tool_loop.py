"""Tool-calling loop tests using a scripted fake LLM provider (no real model)."""
from __future__ import annotations

import json
from datetime import date

import pytest

import app.services.llm as llm_mod
from app.providers.base import LLMTurn, ToolCall
from app.reservations.factory import get_repository, get_service
from app.reservations.repository import JsonReservationRepository
from app.reservations.service import ReservationService
from app.services.memory import ConversationMemory


class FakeLLM:
    """Returns a pre-scripted sequence of LLMTurns, one per complete() call."""

    def __init__(self, turns: list[LLMTurn]):
        self._turns = turns
        self.received: list[list[dict]] = []

    def complete(self, messages, *, tools, max_tokens, temperature) -> LLMTurn:
        self.received.append(list(messages))
        return self._turns.pop(0)

    def format_tool_result(self, call: ToolCall, content: str) -> dict:
        return {"role": "tool", "name": call.name, "content": content}

    def chat(self, messages, *, max_tokens, temperature) -> str:
        return "fallback"


@pytest.fixture
def fresh_service(tmp_path, monkeypatch):
    store = tmp_path / "r.json"
    store.write_text(json.dumps({"reservations": []}), encoding="utf-8")
    svc = ReservationService(JsonReservationRepository(path=store))
    # tools.dispatch() resolves the service via the factory; point it at our temp one.
    get_repository.cache_clear()
    get_service.cache_clear()
    monkeypatch.setattr("app.services.tools.get_service", lambda: svc)
    return svc


def test_create_reservation_via_tool_loop(fresh_service, monkeypatch):
    # Round 1: model asks to create a booking. Round 2: model gives final text.
    create_call = ToolCall(
        id="1",
        name="create_reservation",
        arguments={
            "guest_name": "Grace Hopper",
            "email": "grace@example.com",
            "room_type_id": "deluxe-king",
            "check_in": "2026-10-01",
            "check_out": "2026-10-04",
        },
    )
    fake = FakeLLM([
        LLMTurn(content="", tool_calls=[create_call], assistant_message={"role": "assistant"}),
        LLMTurn(content="You're all set, Grace! Confirmation ABC-RES-000001.", tool_calls=[]),
    ])
    monkeypatch.setattr(llm_mod, "get_llm", lambda: fake)

    reply = llm_mod.generate_reply_with_tools("Book me a deluxe king", ConversationMemory())

    # The booking actually persisted through the real service.
    created = fresh_service.get("ABC-RES-000001")
    assert created.guest_name == "Grace Hopper"
    assert created.nights == 3
    assert "ABC-RES-000001" in reply

    # The tool result was fed back to the model before its final answer.
    second_call_msgs = fake.received[1]
    assert any(m.get("role") == "tool" for m in second_call_msgs)


def test_tool_error_is_returned_as_data(fresh_service, monkeypatch):
    bad_call = ToolCall(id="1", name="lookup_reservation",
                       arguments={"confirmation_number": "DOES-NOT-EXIST"})
    captured = {}

    fake = FakeLLM([
        LLMTurn(content="", tool_calls=[bad_call], assistant_message={"role": "assistant"}),
        LLMTurn(content="I couldn't find that reservation.", tool_calls=[]),
    ])
    monkeypatch.setattr(llm_mod, "get_llm", lambda: fake)

    reply = llm_mod.generate_reply_with_tools("Look up DOES-NOT-EXIST", ConversationMemory())

    # The error came back as a tool message (ok:false), not an exception.
    tool_msg = [m for m in fake.received[1] if m.get("role") == "tool"][0]
    payload = json.loads(tool_msg["content"])
    assert payload["ok"] is False
    assert reply == "I couldn't find that reservation."


def test_loop_respects_round_cap(fresh_service, monkeypatch):
    # Model that ALWAYS asks for a tool would loop forever without the cap.
    loop_call = ToolCall(id="1", name="search_rooms", arguments={})
    always_tools = [
        LLMTurn(content="", tool_calls=[loop_call], assistant_message={"role": "assistant"})
        for _ in range(llm_mod.MAX_TOOL_ROUNDS)
    ]
    fake = FakeLLM(always_tools)
    monkeypatch.setattr(llm_mod, "get_llm", lambda: fake)

    reply = llm_mod.generate_reply_with_tools("rooms?", ConversationMemory())
    assert reply == "fallback"  # falls back to chat() after the cap
