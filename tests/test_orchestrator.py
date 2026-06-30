"""Orchestrator routing tests with stubbed RAG + LLM (no models required)."""
from __future__ import annotations

import app.orchestrator as orch
from app.orchestrator import Receptionist
from app.services.escalation import EscalationReason
from app.services.intent import Domain


class _FakeRag:
    def __init__(self):
        self.calls = 0

    def build_context(self, query, k=None):
        self.calls += 1
        return "Hotel knowledge:\n- Breakfast is 6:30-10:30 AM.", []


def _bot(monkeypatch):
    # Replace the LLM call with a marker so we can assert grounding without a model.
    monkeypatch.setattr(
        orch, "generate_reply",
        lambda user_text, memory, context="": ("[grounded] " if context else "[general] ") + "ok",
    )
    rag = _FakeRag()
    return Receptionist(rag=rag), rag


def test_hotel_question_uses_rag(monkeypatch):
    bot, rag = _bot(monkeypatch)
    r = bot.handle("What time is breakfast?")
    assert r.domain is Domain.HOTEL
    assert rag.calls == 1
    assert r.reply.startswith("[grounded]")


def test_general_knowledge_skips_rag(monkeypatch):
    bot, rag = _bot(monkeypatch)
    r = bot.handle("What is the capital of France?")
    assert r.domain is Domain.GENERAL
    assert rag.calls == 0  # general knowledge must NOT hit the KB
    assert r.reply.startswith("[general]")


def test_out_of_scope_is_canned_no_llm(monkeypatch):
    bot, rag = _bot(monkeypatch)
    # Make the LLM blow up so we prove it is never called for out-of-scope.
    monkeypatch.setattr(orch, "generate_reply",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("LLM called")))
    r = bot.handle("Write me a complete stock trading algorithm")
    assert r.domain is Domain.OUT_OF_SCOPE
    assert rag.calls == 0
    assert "receptionist" in r.reply.lower()


def test_escalation_short_circuits(monkeypatch):
    bot, rag = _bot(monkeypatch)
    r = bot.handle("I want to speak to a manager")
    assert r.escalated is True
    assert r.escalation_reason is EscalationReason.HUMAN_REQUEST
    assert rag.calls == 0


def test_memory_accumulates(monkeypatch):
    bot, _ = _bot(monkeypatch)
    bot.handle("Do you have a pool?")
    bot.handle("What time does it open?")
    assert len(bot.memory) == 4  # 2 turns => 4 messages
