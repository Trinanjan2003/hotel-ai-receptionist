"""PostgreSQL reservation repository (optional).

Selected via RESERVATION_BACKEND=postgres. Uses SQLAlchemy; all imports are lazy
so the free JSON default never requires the driver. Matches the schema in
docs/DESIGN.md (simplified to the reservations table for this layer).
"""
from __future__ import annotations

from app.config import get_settings
from app.logging_config import get_logger
from app.reservations.models import Reservation

log = get_logger(__name__)


class PostgresReservationRepository:
    def __init__(self) -> None:
        from sqlalchemy import (  # noqa: PLC0415
            Column, Date, Float, Integer, String, create_engine,
        )
        from sqlalchemy.orm import declarative_base, sessionmaker  # noqa: PLC0415

        settings = get_settings()
        self._engine = create_engine(settings.database_url, pool_pre_ping=True)
        self._Session = sessionmaker(bind=self._engine)

        Base = declarative_base()

        class ReservationRow(Base):
            __tablename__ = "reservations"
            confirmation_number = Column(String, primary_key=True)
            guest_name = Column(String, nullable=False)
            email = Column(String, nullable=False)
            phone = Column(String)
            room_type_id = Column(String, nullable=False)
            check_in = Column(Date, nullable=False)
            check_out = Column(Date, nullable=False)
            nights = Column(Integer, nullable=False)
            guests = Column(Integer, nullable=False, default=1)
            rate_nightly = Column(Float, nullable=False)
            rate_plan = Column(String, nullable=False, default="Flexible")
            status = Column(String, nullable=False, default="confirmed")
            special_requests = Column(String)

        self._Row = ReservationRow
        Base.metadata.create_all(self._engine)
        log.info("PostgreSQL reservation repository ready")

    def _to_model(self, row) -> Reservation:  # noqa: ANN001
        return Reservation(
            confirmation_number=row.confirmation_number,
            guest_name=row.guest_name,
            email=row.email,
            phone=row.phone,
            room_type_id=row.room_type_id,
            check_in=row.check_in,
            check_out=row.check_out,
            nights=row.nights,
            guests=row.guests,
            rate_nightly=row.rate_nightly,
            rate_plan=row.rate_plan,
            status=row.status,
            special_requests=row.special_requests,
        )

    def _to_row_kwargs(self, r: Reservation) -> dict:
        return {
            "confirmation_number": r.confirmation_number,
            "guest_name": r.guest_name,
            "email": r.email,
            "phone": r.phone,
            "room_type_id": r.room_type_id,
            "check_in": r.check_in,
            "check_out": r.check_out,
            "nights": r.nights,
            "guests": r.guests,
            "rate_nightly": r.rate_nightly,
            "rate_plan": r.rate_plan.value if hasattr(r.rate_plan, "value") else r.rate_plan,
            "status": r.status.value if hasattr(r.status, "value") else r.status,
            "special_requests": r.special_requests,
        }

    def get(self, confirmation_number: str) -> Reservation | None:
        with self._Session() as s:
            row = s.get(self._Row, confirmation_number)
            return self._to_model(row) if row else None

    def add(self, reservation: Reservation) -> None:
        with self._Session() as s:
            s.add(self._Row(**self._to_row_kwargs(reservation)))
            s.commit()

    def update(self, reservation: Reservation) -> None:
        with self._Session() as s:
            row = s.get(self._Row, reservation.confirmation_number)
            if row is None:
                s.add(self._Row(**self._to_row_kwargs(reservation)))
            else:
                for k, v in self._to_row_kwargs(reservation).items():
                    setattr(row, k, v)
            s.commit()

    def list_all(self) -> list[Reservation]:
        with self._Session() as s:
            return [self._to_model(r) for r in s.query(self._Row).all()]
