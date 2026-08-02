"""Select the reservation repository + build the service from settings."""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.reservations.repository import JsonReservationRepository, ReservationRepository
from app.reservations.service import ReservationService


@lru_cache
def get_repository() -> ReservationRepository:
    if get_settings().reservation_backend == "postgres":
        from app.reservations.postgres_repo import PostgresReservationRepository

        return PostgresReservationRepository()
    return JsonReservationRepository()


@lru_cache
def get_service() -> ReservationService:
    return ReservationService(get_repository())
