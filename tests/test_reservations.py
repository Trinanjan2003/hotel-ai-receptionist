"""Reservation service + JSON repository tests. No models / DB / API key needed."""
from __future__ import annotations

import json
from datetime import date

import pytest

from app.reservations.models import RatePlan, ReservationCreate, ReservationUpdate
from app.reservations.repository import JsonReservationRepository
from app.reservations.service import NotFoundError, ReservationError, ReservationService


@pytest.fixture
def service(tmp_path):
    # Empty store in a temp file so the seed data is never touched.
    store = tmp_path / "reservations.json"
    store.write_text(json.dumps({"reservations": []}), encoding="utf-8")
    repo = JsonReservationRepository(path=store)
    return ReservationService(repo)


def _booking(**overrides):
    base = dict(
        guest_name="Test Guest",
        email="test@example.com",
        room_type_id="deluxe-king",
        check_in=date(2026, 9, 1),
        check_out=date(2026, 9, 4),
        guests=2,
    )
    base.update(overrides)
    return ReservationCreate(**base)


def test_create_computes_nights_rate_and_id(service):
    r = service.create(_booking())
    assert r.confirmation_number == "ABC-RES-000001"
    assert r.nights == 3
    assert r.rate_nightly == 14400.0        # deluxe-king base rate (INR)
    assert r.status.value == "confirmed"


def test_confirmation_numbers_increment(service):
    a = service.create(_booking())
    b = service.create(_booking())
    assert a.confirmation_number == "ABC-RES-000001"
    assert b.confirmation_number == "ABC-RES-000002"


def test_non_refundable_gets_advance_discount(service):
    r = service.create(_booking(rate_plan=RatePlan.NON_REFUNDABLE))
    assert r.rate_nightly == round(14400.0 * 0.80, 2)  # 11520.0 (INR)


def test_unknown_room_type_rejected(service):
    with pytest.raises(ReservationError):
        service.create(_booking(room_type_id="penthouse-of-dreams"))


def test_checkout_must_be_after_checkin():
    with pytest.raises(Exception):  # pydantic validation error
        _booking(check_in=date(2026, 9, 4), check_out=date(2026, 9, 1))


def test_get_missing_raises(service):
    with pytest.raises(NotFoundError):
        service.get("ABC-RES-999999")


def test_modify_recomputes_nights(service):
    r = service.create(_booking())
    updated = service.modify(r.confirmation_number,
                            ReservationUpdate(check_out=date(2026, 9, 6)))
    assert updated.nights == 5
    assert updated.confirmation_number == r.confirmation_number


def test_cancel_is_idempotent(service):
    r = service.create(_booking())
    first = service.cancel(r.confirmation_number)
    second = service.cancel(r.confirmation_number)
    assert first.status.value == "cancelled"
    assert second.status.value == "cancelled"


def test_cannot_modify_cancelled(service):
    r = service.create(_booking())
    service.cancel(r.confirmation_number)
    with pytest.raises(ReservationError):
        service.modify(r.confirmation_number, ReservationUpdate(guests=3))


def test_persists_across_repository_instances(tmp_path):
    store = tmp_path / "reservations.json"
    store.write_text(json.dumps({"reservations": []}), encoding="utf-8")
    svc1 = ReservationService(JsonReservationRepository(path=store))
    created = svc1.create(_booking())
    # New repo instance reading the same file should see it.
    svc2 = ReservationService(JsonReservationRepository(path=store))
    assert svc2.get(created.confirmation_number).guest_name == "Test Guest"
