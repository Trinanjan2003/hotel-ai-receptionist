"""Reservation storage: repository protocol + a free JSON-file implementation.

The protocol lets the service layer stay storage-agnostic. The JSON store is the
free default (no database to install). A PostgreSQL implementation lives in
`postgres_repo.py` and is selected via RESERVATION_BACKEND=postgres.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Protocol, runtime_checkable

from app.config import DATA_DIR
from app.logging_config import get_logger
from app.reservations.models import Reservation

log = get_logger(__name__)


@runtime_checkable
class ReservationRepository(Protocol):
    def get(self, confirmation_number: str) -> Reservation | None: ...
    def add(self, reservation: Reservation) -> None: ...
    def update(self, reservation: Reservation) -> None: ...
    def list_all(self) -> list[Reservation]: ...


class JsonReservationRepository:
    """File-backed store. Thread-safe for the single-process MVP/web server.

    Reads/writes data/reservations.json, preserving the original file shape
    ({"reservations": [...]}) so it stays human-readable and demo-friendly.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (DATA_DIR / "reservations.json")
        self._lock = threading.Lock()

    def _read_raw(self) -> dict:
        if not self._path.exists():
            return {"reservations": []}
        with self._path.open(encoding="utf-8") as f:
            return json.load(f)

    def _load(self) -> dict[str, Reservation]:
        raw = self._read_raw()
        out: dict[str, Reservation] = {}
        for item in raw.get("reservations", []):
            # Tolerate the seed file's extra/missing fields.
            item = {k: v for k, v in item.items() if not k.startswith("_")}
            try:
                res = Reservation(**item)
                out[res.confirmation_number] = res
            except Exception:  # noqa: BLE001
                log.warning("Skipping malformed reservation record: %s",
                            item.get("confirmation_number"))
        return out

    def _write(self, records: dict[str, Reservation]) -> None:
        raw = self._read_raw()
        comment = raw.get("_comment")
        payload: dict = {}
        if comment:
            payload["_comment"] = comment
        payload["reservations"] = [
            json.loads(r.model_dump_json()) for r in records.values()
        ]
        tmp = self._path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, default=str)
        tmp.replace(self._path)  # atomic on the same filesystem

    def get(self, confirmation_number: str) -> Reservation | None:
        with self._lock:
            return self._load().get(confirmation_number)

    def add(self, reservation: Reservation) -> None:
        with self._lock:
            records = self._load()
            records[reservation.confirmation_number] = reservation
            self._write(records)

    def update(self, reservation: Reservation) -> None:
        with self._lock:
            records = self._load()
            records[reservation.confirmation_number] = reservation
            self._write(records)

    def list_all(self) -> list[Reservation]:
        with self._lock:
            return list(self._load().values())
