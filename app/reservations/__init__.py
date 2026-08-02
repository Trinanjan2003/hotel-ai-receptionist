"""Reservation domain: models, pluggable storage, and service logic.

Storage is behind a repository interface so the free default (a JSON file) can be
swapped for PostgreSQL via RESERVATION_BACKEND without touching the API layer.
"""
