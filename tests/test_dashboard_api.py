"""Tests for the dashboard read endpoints (catalog, stats, list) + SPA serving.

These exercise the data the enterprise frontend depends on. They use the seed
``data/*.json`` store and need no models or API keys.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app
from app.services.catalog import list_rooms, room_name
from app.services.stats import dashboard_stats

client = TestClient(app)


def test_catalog_lists_rooms_with_rates():
    rooms = list_rooms()
    assert len(rooms) == 6
    deluxe = next(r for r in rooms if r["id"] == "deluxe-king")
    assert deluxe["base_nightly"] == 14400
    assert deluxe["weekend_nightly"] == 16800
    assert deluxe["peak_nightly"] == 20000
    assert room_name("deluxe-king") == "Deluxe King"
    assert room_name("nonexistent") == "nonexistent"  # graceful fallback


def test_dashboard_stats_shape_and_values():
    stats = dashboard_stats()
    kpis = stats["kpis"]
    # Derived purely from the store, never synthetic.
    assert kpis["active_reservations"] >= 0
    assert kpis["total_revenue"] >= 0
    assert 0 <= kpis["occupancy_pct"] <= 100
    assert len(stats["revenue_by_room"]) == 6  # one row per room type
    assert {p["plan"] for p in stats["rate_plan_breakdown"]} == {
        "Flexible",
        "Non-refundable",
    }
    # revenue_by_room rows carry the human room name + counts
    assert all("name" in row and "bookings" in row for row in stats["revenue_by_room"])


def test_api_read_endpoints():
    assert client.get("/v1/rooms").status_code == 200
    assert len(client.get("/v1/rooms").json()) == 6

    r = client.get("/v1/stats")
    assert r.status_code == 200
    assert "kpis" in r.json()

    lst = client.get("/v1/reservations")
    assert lst.status_code == 200
    assert isinstance(lst.json(), list)


def test_index_serves_a_frontend():
    r = client.get("/")
    assert r.status_code == 200
    # Either the compiled SPA (has #root) or the fallback page (has a title).
    assert ("<div id=\"root\">" in r.text) or ("Virtual Receptionist" in r.text)
