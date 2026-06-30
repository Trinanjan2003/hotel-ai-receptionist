"""Human-escalation detection.

A lightweight, deterministic first pass so urgent situations never depend on an
LLM round-trip. In production this would create a ticket / ring a SIP endpoint /
notify staff via the PMS. Here it returns a structured signal the loop can act on.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class EscalationReason(str, Enum):
    EMERGENCY = "emergency"
    HUMAN_REQUEST = "human_request"
    COMPLAINT = "complaint"
    NONE = "none"


@dataclass
class EscalationResult:
    should_escalate: bool
    reason: EscalationReason


_EMERGENCY = re.compile(
    r"\b(emergency|fire|smoke|ambulance|police|injured|hurt|bleeding|"
    r"heart attack|can't breathe|cannot breathe|help me|break ?in|robbed)\b",
    re.IGNORECASE,
)
_HUMAN = re.compile(
    r"\b(speak|talk|connect|transfer|put me through)\b.{0,20}\b(human|person|"
    r"someone|agent|manager|staff|receptionist|representative|real person)\b"
    r"|\b(human|real person|live agent|manager)\b",
    re.IGNORECASE,
)
_COMPLAINT = re.compile(
    r"\b(complaint|complain|unacceptable|terrible|awful|furious|"
    r"refund|disgusting|dirty|never staying|worst|sue|lawyer)\b",
    re.IGNORECASE,
)


def detect(text: str) -> EscalationResult:
    if _EMERGENCY.search(text):
        return EscalationResult(True, EscalationReason.EMERGENCY)
    if _HUMAN.search(text):
        return EscalationResult(True, EscalationReason.HUMAN_REQUEST)
    if _COMPLAINT.search(text):
        return EscalationResult(True, EscalationReason.COMPLAINT)
    return EscalationResult(False, EscalationReason.NONE)
