"""Turn orchestration: ties intent, escalation, RAG, and the LLM together.

Kept UI-agnostic so both the CLI loop and a future API/telephony layer can reuse it.
"""
from __future__ import annotations

from dataclasses import dataclass

from typing import TYPE_CHECKING

from app.logging_config import get_logger
from app.prompts import escalation_reply, out_of_scope_reply
from app.services import escalation, intent
from app.services.llm import generate_reply, generate_reply_with_tools
from app.services.memory import ConversationMemory

# Intents where the model may need to act on bookings via tool-calls.
_TOOL_INTENTS = {intent.Intent.RESERVATION, intent.Intent.ROOMS}

if TYPE_CHECKING:  # avoid importing chromadb unless RAG is actually constructed
    from app.rag.engine import RagEngine

log = get_logger(__name__)


@dataclass
class TurnResult:
    reply: str
    domain: intent.Domain
    intent: intent.Intent
    escalated: bool
    escalation_reason: escalation.EscalationReason


class Receptionist:
    def __init__(self, rag: "RagEngine | None" = None, max_history_turns: int = 8) -> None:
        self.memory = ConversationMemory(max_turns=max_history_turns)
        self._rag = rag
        self._pending_reservation = False

    def _ensure_rag(self) -> "RagEngine":
        if self._rag is None:
            from app.rag.engine import RagEngine  # lazy: only needs chromadb when used

            self._rag = RagEngine()
        return self._rag

    def handle(self, user_text: str) -> TurnResult:
        user_text = user_text.strip()

        # 1) Safety / escalation first — never gated behind the LLM.
        esc = escalation.detect(user_text)
        if esc.should_escalate:
            reply = escalation_reply()
            self.memory.add_user(user_text)
            self.memory.add_assistant(reply)
            log.info("Escalating: %s", esc.reason.value)
            return TurnResult(
                reply,
                intent.Domain.HOTEL,
                intent.Intent.UNKNOWN,
                True,
                esc.reason,
            )

        # 2) Intent + domain.
        cls = intent.classify(user_text)

        # 3) If we are waiting for confirmation of a reservation,
        #    treat short confirmation messages as reservation turns.
        if self._pending_reservation and intent.is_reservation_confirmation(user_text):
            cls = intent.IntentResult(
                intent.Domain.HOTEL,
                intent.Intent.RESERVATION,
            )

        # 4) Out-of-scope -> canned refusal, no LLM call.
        if cls.domain is intent.Domain.OUT_OF_SCOPE:
            reply = out_of_scope_reply()
            self.memory.add_user(user_text)
            self.memory.add_assistant(reply)
            return TurnResult(
                reply,
                cls.domain,
                cls.intent,
                False,
                escalation.EscalationReason.NONE,
            )

        # 5) Build RAG context for hotel turns.
        context = ""
        if cls.domain is intent.Domain.HOTEL:
            context, _chunks = self._ensure_rag().build_context(user_text)

        # 6) Reservation/room intents use the tool-enabled LLM.
        if cls.intent in _TOOL_INTENTS:
            reply = generate_reply_with_tools(
                user_text,
                self.memory,
                context=context,
            )
        else:
            reply = generate_reply(
                user_text,
                self.memory,
                context=context,
            )

        # 7) Remember whether this turn is part of a reservation flow.
        if cls.intent is intent.Intent.RESERVATION:
            self._pending_reservation = True

        # Once the reservation has actually been completed, we can clear this.
        if "confirmed" in reply.lower() and cls.intent is intent.Intent.RESERVATION:
            self._pending_reservation = False

        self.memory.add_user(user_text)
        self.memory.add_assistant(reply)

        return TurnResult(
            reply,
            cls.domain,
            cls.intent,
            False,
            escalation.EscalationReason.NONE,
        )