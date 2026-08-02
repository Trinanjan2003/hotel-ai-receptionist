"""Reservation data models (Pydantic) shared by storage, service, and API."""
from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator


class ReservationStatus(str, Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class RatePlan(str, Enum):
    FLEXIBLE = "Flexible"
    NON_REFUNDABLE = "Non-refundable"


class Reservation(BaseModel):
    """A stored reservation. `confirmation_number` is the public identifier."""

    confirmation_number: str
    guest_name: str
    email: str
    phone: str | None = None
    room_type_id: str
    check_in: date
    check_out: date
    nights: int
    guests: int = 1
    rate_nightly: float
    rate_plan: RatePlan = RatePlan.FLEXIBLE
    status: ReservationStatus = ReservationStatus.CONFIRMED
    special_requests: str | None = None


class ReservationCreate(BaseModel):
    """Inbound payload to create a reservation. Server computes nights & rate."""

    guest_name: str = Field(min_length=1)
    email: EmailStr
    phone: str | None = None
    room_type_id: str
    check_in: date
    check_out: date
    guests: int = Field(default=1, ge=1)
    rate_plan: RatePlan = RatePlan.FLEXIBLE
    special_requests: str | None = None

    @field_validator("check_out")
    @classmethod
    def _checkout_after_checkin(cls, v: date, info):  # noqa: ANN001
        check_in = info.data.get("check_in")
        if check_in and v <= check_in:
            raise ValueError("check_out must be after check_in")
        return v


class ReservationUpdate(BaseModel):
    """Partial update. Only provided fields are changed."""

    check_in: date | None = None
    check_out: date | None = None
    guests: int | None = Field(default=None, ge=1)
    room_type_id: str | None = None
    special_requests: str | None = None
