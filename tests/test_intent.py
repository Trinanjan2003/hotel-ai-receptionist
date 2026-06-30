"""Tests for the deterministic intent/domain classifier. No API key required."""
from __future__ import annotations

import pytest

from app.services.intent import Domain, Intent, classify


@pytest.mark.parametrize(
    "text,expected_intent",
    [
        ("Do you have any deluxe rooms available tomorrow?", Intent.ROOMS),
        ("What time is breakfast served?", Intent.FOOD),
        ("Do you have parking?", Intent.AMENITIES),
        ("What time is check-in?", Intent.CHECK_IN_OUT),
        ("I want to cancel my reservation", Intent.RESERVATION),
        ("Are pets allowed?", Intent.POLICIES),
        ("How far is the airport?", Intent.LOCAL),
        ("What is your address?", Intent.HOTEL_INFO),
    ],
)
def test_hotel_intents(text, expected_intent):
    result = classify(text)
    assert result.domain is Domain.HOTEL
    assert result.intent is expected_intent


@pytest.mark.parametrize(
    "text",
    ["What is 2 + 2?", "What is the capital of France?"],
)
def test_general_knowledge(text):
    assert classify(text).domain is Domain.GENERAL


@pytest.mark.parametrize(
    "text",
    [
        "Teach me advanced quantum mechanics.",
        "Write me a complete stock trading algorithm.",
        "Build me a website with a login function.",
        "Give me legal advice about my lawsuit.",
    ],
)
def test_out_of_scope(text):
    assert classify(text).domain is Domain.OUT_OF_SCOPE


def test_small_talk_stays_in_hotel_domain():
    assert classify("Hello there!").intent is Intent.SMALL_TALK
