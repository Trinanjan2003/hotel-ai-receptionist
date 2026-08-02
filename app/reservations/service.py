"""Reservation business logic: pricing, creation, modification, cancellation.

Stateless aside from the injected repository, so it's reusable by the REST API
and (later) by the LLM via tool-calls.
"""
from __future__ import annotations

import json
from datetime import date

from app.config import DATA_DIR
from app.logging_config import get_logger
from app.reservations.models import (
    RatePlan,
    Reservation,
    ReservationCreate,
    ReservationStatus,
    ReservationUpdate,
)
from app.reservations.repository import ReservationRepository

log = get_logger(__name__)


class ReservationError(Exception):
    """Domain error (e.g. unknown room type, cancelling a non-refundable booking)."""


class NotFoundError(ReservationError):
    pass


def _load_pricing() -> dict[str, dict]:
    data = json.loads((DATA_DIR / "pricing.json").read_text(encoding="utf-8"))
    return {r["room_type_id"]: r for r in data["rates"]}


def _load_room_ids() -> set[str]:
    data = json.loads((DATA_DIR / "rooms.json").read_text(encoding="utf-8"))
    return {r["id"] for r in data["room_types"]}


class ReservationService:
    def __init__(self, repo: ReservationRepository) -> None:
        self._repo = repo
        self._pricing = _load_pricing()
        self._room_ids = _load_room_ids()

    # ---------------------------------------------------------------- helpers
    def _nightly_rate(self, room_type_id: str, plan: RatePlan) -> float:
        rate = self._pricing.get(room_type_id)
        if not rate:
            raise ReservationError(f"Unknown room type '{room_type_id}'.")
        base = float(rate["base_nightly"])
        # Advance-purchase non-refundable discount mirrors pricing.json.
        return round(base * 0.80, 2) if plan is RatePlan.NON_REFUNDABLE else base

    def _next_confirmation_number(self) -> str:
        """Deterministic, collision-free id derived from existing records.

        Format ABC-RES-NNNNNN. Avoids time/random so it's reproducible and easy
        to test; production would use a DB sequence or UUID.
        """
        existing = self._repo.list_all()
        max_seq = 0
        for r in existing:
            tail = r.confirmation_number.rsplit("-", 1)[-1]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
        return f"ABC-RES-{max_seq + 1:06d}"

    @staticmethod
    def _nights(check_in: date, check_out: date) -> int:
        return (check_out - check_in).days

    # ------------------------------------------------------------------ CRUD
    def create(self, payload: ReservationCreate) -> Reservation:
        if payload.room_type_id not in self._room_ids:
            raise ReservationError(f"Unknown room type '{payload.room_type_id}'.")
        nights = self._nights(payload.check_in, payload.check_out)
        if nights < 1:
            raise ReservationError("Stay must be at least one night.")
        rate = self._nightly_rate(payload.room_type_id, payload.rate_plan)

        reservation = Reservation(
            confirmation_number=self._next_confirmation_number(),
            guest_name=payload.guest_name,
            email=str(payload.email),
            phone=payload.phone,
            room_type_id=payload.room_type_id,
            check_in=payload.check_in,
            check_out=payload.check_out,
            nights=nights,
            guests=payload.guests,
            rate_nightly=rate,
            rate_plan=payload.rate_plan,
            status=ReservationStatus.CONFIRMED,
            special_requests=payload.special_requests,
        )
        self._repo.add(reservation)
        log.info("Created reservation %s", reservation.confirmation_number)
        return reservation

    def get(self, confirmation_number: str) -> Reservation:
        res = self._repo.get(confirmation_number)
        if res is None:
            raise NotFoundError(f"Reservation '{confirmation_number}' not found.")
        return res

    def list_all(self) -> list[Reservation]:
        """All reservations, newest confirmation number first (read-only views)."""
        records = self._repo.list_all()
        return sorted(records, key=lambda r: r.confirmation_number, reverse=True)

    def modify(self, confirmation_number: str, changes: ReservationUpdate) -> Reservation:
        res = self.get(confirmation_number)
        if res.status is ReservationStatus.CANCELLED:
            raise ReservationError("Cannot modify a cancelled reservation.")

        data = res.model_dump()
        for field in ("check_in", "check_out", "guests", "room_type_id", "special_requests"):
            new_val = getattr(changes, field)
            if new_val is not None:
                data[field] = new_val

        if data["room_type_id"] not in self._room_ids:
            raise ReservationError(f"Unknown room type '{data['room_type_id']}'.")
        if self._nights(data["check_in"], data["check_out"]) < 1:
            raise ReservationError("check_out must be after check_in.")

        data["nights"] = self._nights(data["check_in"], data["check_out"])
        data["rate_nightly"] = self._nightly_rate(data["room_type_id"], res.rate_plan)
        updated = Reservation(**data)
        self._repo.update(updated)
        log.info("Modified reservation %s", confirmation_number)
        return updated

    def cancel(self, confirmation_number: str) -> Reservation:
        res = self.get(confirmation_number)
        if res.status is ReservationStatus.CANCELLED:
            return res  # idempotent
        if res.rate_plan is RatePlan.NON_REFUNDABLE:
            # Allowed, but flag that no refund applies (policy in policies.json).
            log.info("Cancelling non-refundable reservation %s (no refund)", confirmation_number)
        cancelled = res.model_copy(update={"status": ReservationStatus.CANCELLED})
        self._repo.update(cancelled)
        log.info("Cancelled reservation %s", confirmation_number)
        return cancelled
