"""Intent + domain classification.

Two-stage by design:
  1. Cheap deterministic keyword pass for the common hotel intents and obvious
     out-of-scope requests. No API call, instant, free.
  2. Optional LLM fallback for ambiguous input (kept small; uses the chat model).

The `domain` decides routing in main.py:
  - HOTEL   -> run RAG + LLM grounded answer
  - GENERAL -> let the LLM answer briefly (system prompt allows this)
  - OUT_OF_SCOPE -> canned refusal, no LLM call needed
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class Domain(str, Enum):
    HOTEL = "hotel"
    GENERAL = "general"
    OUT_OF_SCOPE = "out_of_scope"


class Intent(str, Enum):
    HOTEL_INFO = "hotel_info"
    ROOMS = "rooms"
    RESERVATION = "reservation"
    CHECK_IN_OUT = "check_in_out"
    AMENITIES = "amenities"
    FOOD = "food"
    POLICIES = "policies"
    LOCAL = "local"
    GENERAL_KNOWLEDGE = "general_knowledge"
    OUT_OF_SCOPE = "out_of_scope"
    SMALL_TALK = "small_talk"
    UNKNOWN = "unknown"


@dataclass
class IntentResult:
    domain: Domain
    intent: Intent


def _contains(text: str, keyword: str) -> bool:
    """Whole-word(s) match so short keywords like 'king' don't match 'parking'."""
    return re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text) is not None


# --- keyword tables -------------------------------------------------------
_HOTEL_KEYWORDS: dict[Intent, tuple[str, ...]] = {
    Intent.CHECK_IN_OUT: ("check in", "check-in", "checkin", "check out", "check-out",
                          "checkout", "early arrival", "late check"),
    Intent.RESERVATION: ("reservation", "reserve", "booking", "book a", "cancel my",
                         "confirmation number", "modify", "reschedule", "my stay"),
    Intent.ROOMS: ("room", "suite", "king", "queen", "bed", "occupancy", "availability",
                  "available", "vacancy", "rate", "price", "cost", "how much"),
    Intent.AMENITIES: ("pool", "gym", "fitness", "spa", "wifi", "wi-fi", "parking",
                      "shuttle", "laundry", "business center", "concierge", "ev charging"),
    Intent.FOOD: ("breakfast", "lunch", "dinner", "restaurant", "menu", "room service",
                 "bar", "dining", "food", "eat", "vegetarian", "vegan"),
    Intent.POLICIES: ("policy", "policies", "pet", "pets", "dog", "dogs", "smoking", "smoke",
                     "refund", "cancellation", "cancel", "deposit", "children", "child",
                     "kids", "payment", "quiet hours"),
    Intent.LOCAL: ("nearby", "attraction", "airport", "directions", "transport", "trolley",
                  "taxi", "beach", "zoo", "downtown", "how far", "distance"),
    Intent.HOTEL_INFO: ("address", "located", "location", "phone", "email", "website",
                       "contact", "how many rooms", "front desk", "languages"),
}

_GENERAL_KNOWLEDGE = re.compile(
    r"(\d+\s*[\+\-\*x/]\s*\d+)"                       # simple arithmetic
    r"|\bcapital of\b"
    r"|\bwhat (day|time|year) is it\b"
    r"|\bwho (wrote|painted|invented)\b",
    re.IGNORECASE,
)

# Things we explicitly will not do, even though they're "general".
_OUT_OF_SCOPE = re.compile(
    r"\b(write|build|code|program|implement|debug)\b.{0,40}"
    r"\b(algorithm|app|website|script|function|program|software|smart contract)\b"
    r"|\b(quantum mechanics|calculus|essay|poem|homework|thesis|dissertation)\b"
    r"|\b(stock|trading|crypto|invest|medical|diagnos|legal advice|lawsuit)\b"
    r"|\b(translate this document|write me a)\b",
    re.IGNORECASE,
)

_SMALL_TALK = re.compile(
    r"^\s*(hi|hello|hey|good (morning|afternoon|evening)|thanks|thank you|"
    r"bye|goodbye|how are you)\b",
    re.IGNORECASE,
)

def is_reservation_confirmation(text: str) -> bool:
    """Return True when the guest is confirming a pending reservation."""

    t = text.strip().lower()

    confirmation_patterns = (
        r"^yes$",
        r"^yes[,.]?$",
        r"^yes book$",
        r"^yes,? book$",
        r"^book it$",
        r"^go ahead$",
        r"^confirm$",
        r"^confirmed$",
        r"^that's correct$",
        r"^that is correct$",
        r"^correct$",
        r"^proceed$",
        r"^please proceed$",
        r"^yes please$",
        r"^yes book and send email$",
        r"^yes,? book and send email$",
        r"^confirm the reservation$",
        r"^confirm the booking$",
        r"^yes,? confirm.*$",
    )

    return any(re.fullmatch(pattern, t) for pattern in confirmation_patterns)

def classify(text: str) -> IntentResult:
    """Deterministic classifier. Cheap, explainable, good enough for the MVP."""
    t = text.strip().lower()

    if _SMALL_TALK.search(t):
        return IntentResult(Domain.HOTEL, Intent.SMALL_TALK)

    # Out-of-scope check first so "write me a trading algorithm" never looks like
    # a price question via the word "cost".
    if _OUT_OF_SCOPE.search(t):
        return IntentResult(Domain.OUT_OF_SCOPE, Intent.OUT_OF_SCOPE)

    # Hotel keywords — first matching intent wins, in priority order.
    for intent, keywords in _HOTEL_KEYWORDS.items():
        if any(_contains(t, k) for k in keywords):
            return IntentResult(Domain.HOTEL, intent)

    if _GENERAL_KNOWLEDGE.search(t):
        return IntentResult(Domain.GENERAL, Intent.GENERAL_KNOWLEDGE)

    # Default: treat as a hotel question and let RAG decide if it has an answer.
    return IntentResult(Domain.HOTEL, Intent.UNKNOWN)
