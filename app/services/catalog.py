"""Read-only catalog access: room types joined with their nightly rates.

Used by the dashboard's Rooms view and room-rate analytics. Pure file reads of
``data/rooms.json`` + ``data/pricing.json`` so it works with the free local stack
(no database required).
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from app.config import DATA_DIR


@lru_cache
def _rooms_raw() -> list[dict[str, Any]]:
    data = json.loads((DATA_DIR / "rooms.json").read_text(encoding="utf-8"))
    return data["room_types"]


@lru_cache
def _pricing_raw() -> dict[str, dict[str, Any]]:
    data = json.loads((DATA_DIR / "pricing.json").read_text(encoding="utf-8"))
    return {r["room_type_id"]: r for r in data["rates"]}


def list_rooms() -> list[dict[str, Any]]:
    """Room types with their base/weekend/peak nightly rates attached."""
    prices = _pricing_raw()
    out: list[dict[str, Any]] = []
    for room in _rooms_raw():
        rate = prices.get(room["id"], {})
        out.append(
            {
                **room,
                "base_nightly": rate.get("base_nightly"),
                "weekend_nightly": rate.get("weekend_nightly"),
                "peak_nightly": rate.get("peak_nightly"),
            }
        )
    return out


def room_name(room_type_id: str) -> str:
    for room in _rooms_raw():
        if room["id"] == room_type_id:
            return room["name"]
    return room_type_id
