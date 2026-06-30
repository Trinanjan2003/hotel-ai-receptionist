-- Schema for the production PostgreSQL reservation store.
-- Mirrors app/reservations/models.py and docs/DESIGN.md. Loaded automatically by
-- the postgres container on first start (mounted into docker-entrypoint-initdb.d).

CREATE TABLE IF NOT EXISTS reservations (
    confirmation_number TEXT PRIMARY KEY,
    guest_name          TEXT NOT NULL,
    email               TEXT NOT NULL,
    phone               TEXT,
    room_type_id        TEXT NOT NULL,
    check_in            DATE NOT NULL,
    check_out           DATE NOT NULL,
    nights              INTEGER NOT NULL,
    guests              INTEGER NOT NULL DEFAULT 1,
    rate_nightly        DOUBLE PRECISION NOT NULL,
    rate_plan           TEXT NOT NULL DEFAULT 'Flexible',
    status              TEXT NOT NULL DEFAULT 'confirmed',
    special_requests    TEXT,
    CONSTRAINT date_order CHECK (check_out > check_in)
);

CREATE INDEX IF NOT EXISTS idx_reservations_email   ON reservations (email);
CREATE INDEX IF NOT EXISTS idx_reservations_checkin ON reservations (check_in);
