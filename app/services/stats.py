"""Dashboard analytics computed from real reservation + catalog data.

Everything here is derived from ``data/reservations.json`` (or Postgres) and the
room catalog — no synthetic numbers — so the UI reflects the actual store.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from functools import lru_cache
from typing import Any

from app.config import DATA_DIR
from app.reservations.factory import get_service
from app.reservations.models import RatePlan, ReservationStatus
from app.services.catalog import list_rooms


@lru_cache
def _total_rooms() -> int:
    try:
        info = json.loads((DATA_DIR / "hotel_info.json").read_text(encoding="utf-8"))
        return int(info.get("total_rooms", 180))
    except Exception:  # noqa: BLE001
        return 180


def _occupancy_estimate(active_nights: int) -> float:
    """Rough occupancy proxy: booked room-nights vs. capacity over a 30-night window.

    Honest approximation for the demo store (capacity = total_rooms * 30 nights).
    """
    capacity = max(_total_rooms() * 30, 1)
    return round(min(active_nights / capacity * 100, 100), 1)


def dashboard_stats() -> dict[str, Any]:
    reservations = get_service().list_all()
    active = [r for r in reservations if r.status is ReservationStatus.CONFIRMED]
    cancelled = [r for r in reservations if r.status is ReservationStatus.CANCELLED]

    total_revenue = sum(r.rate_nightly * r.nights for r in active)
    total_nights = sum(r.nights for r in active)
    avg_nightly = round(total_revenue / total_nights, 2) if total_nights else 0.0
    avg_los = round(total_nights / len(active), 1) if active else 0.0

    # Revenue + bookings grouped by room type (for the bar/area charts).
    by_room_rev: dict[str, float] = defaultdict(float)
    by_room_count: Counter[str] = Counter()
    for r in active:
        by_room_rev[r.room_type_id] += r.rate_nightly * r.nights
        by_room_count[r.room_type_id] += 1

    revenue_by_room = [
        {
            "room_type_id": room["id"],
            "name": room["name"],
            "revenue": round(by_room_rev.get(room["id"], 0.0), 2),
            "bookings": by_room_count.get(room["id"], 0),
        }
        for room in list_rooms()
    ]

    rate_plan_split = Counter(r.rate_plan.value for r in active)
    plan_breakdown = [
        {"plan": RatePlan.FLEXIBLE.value, "count": rate_plan_split.get(RatePlan.FLEXIBLE.value, 0)},
        {
            "plan": RatePlan.NON_REFUNDABLE.value,
            "count": rate_plan_split.get(RatePlan.NON_REFUNDABLE.value, 0),
        },
    ]

    # Upcoming check-ins timeline (count by check-in date).
    by_date: Counter[str] = Counter()
    for r in active:
        by_date[r.check_in.isoformat()] += 1
    timeline = [
        {"date": d, "checkins": c} for d, c in sorted(by_date.items())
    ]

    guests = sum(r.guests for r in active)

    return {
        "kpis": {
            "active_reservations": len(active),
            "cancelled_reservations": len(cancelled),
            "total_revenue": round(total_revenue, 2),
            "avg_nightly_rate": avg_nightly,
            "avg_length_of_stay": avg_los,
            "total_guests": guests,
            "room_nights": total_nights,
            "occupancy_pct": _occupancy_estimate(total_nights),
        },
        "revenue_by_room": revenue_by_room,
        "rate_plan_breakdown": plan_breakdown,
        "checkin_timeline": timeline,
    }
