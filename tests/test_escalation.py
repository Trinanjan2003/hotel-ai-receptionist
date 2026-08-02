"""Tests for escalation detection. No API key required."""
from __future__ import annotations

import pytest

from app.services.escalation import EscalationReason, detect


@pytest.mark.parametrize(
    "text,reason",
    [
        ("There's a fire on my floor!", EscalationReason.EMERGENCY),
        ("Someone is injured, I need help me now", EscalationReason.EMERGENCY),
        ("Can I speak to a human please", EscalationReason.HUMAN_REQUEST),
        ("I want to talk to a manager", EscalationReason.HUMAN_REQUEST),
        ("This is unacceptable, I want a refund", EscalationReason.COMPLAINT),
    ],
)
def test_escalates(text, reason):
    result = detect(text)
    assert result.should_escalate is True
    assert result.reason is reason


@pytest.mark.parametrize(
    "text",
    ["What time is breakfast?", "Do you have a pool?", "I'd like to book a room."],
)
def test_no_escalation(text):
    assert detect(text).should_escalate is False
