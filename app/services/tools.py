"""Reservation tool definitions + dispatcher for LLM tool-calling.

The model sees the schemas in TOOL_SCHEMAS and may emit tool calls; `dispatch()`
executes them against the real ReservationService and returns a string result the
model reads back. Errors are returned as data (not raised) so the model can explain
them to the guest naturally.
"""
from __future__ import annotations

import json
from typing import Any

from app.logging_config import get_logger
from app.reservations.factory import get_service
from app.reservations.models import ReservationCreate, ReservationUpdate
from app.reservations.service import NotFoundError, ReservationError
from app.services.email import send_reservation_confirmation

log = get_logger(__name__)


# OpenAI-style function schemas (Ollama accepts the same shape).
TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_rooms",
            "description": "List the hotel's room types with nightly base rates and "
                          "occupancy. Use when a guest asks what rooms are available or "
                          "how much a room costs.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_reservation",
            "description": "Create a new room reservation. Only call once you have the "
                          "guest's name, email, room type id, check-in and check-out dates "
                          "(YYYY-MM-DD). Confirm details with the guest before booking.",
            "parameters": {
                "type": "object",
                "properties": {
                    "guest_name": {"type": "string"},
                    "email": {"type": "string"},
                    "phone": {"type": "string"},
                    "room_type_id": {
                        "type": "string",
                        "description": "One of: standard-queen, deluxe-king, double-queen, "
                                      "junior-suite, executive-suite, accessible-king",
                    },
                    "check_in": {"type": "string", "description": "YYYY-MM-DD"},
                    "check_out": {"type": "string", "description": "YYYY-MM-DD"},
                    "guests": {"type": "integer"},
                    "rate_plan": {"type": "string", "enum": ["Flexible", "Non-refundable"]},
                    "special_requests": {"type": "string"},
                },
                "required": ["guest_name", "email", "room_type_id", "check_in", "check_out"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_reservation",
            "description": "Look up an existing reservation by its confirmation number "
                          "(e.g. ABC-RES-000001 or ABC-2026-000123).",
            "parameters": {
                "type": "object",
                "properties": {"confirmation_number": {"type": "string"}},
                "required": ["confirmation_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "modify_reservation",
            "description": "Change dates, guest count, room type, or special requests on an "
                          "existing reservation. Provide only the fields that change.",
            "parameters": {
                "type": "object",
                "properties": {
                    "confirmation_number": {"type": "string"},
                    "check_in": {"type": "string", "description": "YYYY-MM-DD"},
                    "check_out": {"type": "string", "description": "YYYY-MM-DD"},
                    "guests": {"type": "integer"},
                    "room_type_id": {"type": "string"},
                    "special_requests": {"type": "string"},
                },
                "required": ["confirmation_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_reservation",
            "description": "Cancel an existing reservation by confirmation number. Warn the "
                          "guest first if the booking is non-refundable.",
            "parameters": {
                "type": "object",
                "properties": {"confirmation_number": {"type": "string"}},
                "required": ["confirmation_number"],
            },
        },
    },
]

TOOL_NAMES = {t["function"]["name"] for t in TOOL_SCHEMAS}


def _ok(data: Any) -> str:
    return json.dumps({"ok": True, "data": data}, default=str)


def _err(message: str) -> str:
    return json.dumps({"ok": False, "error": message})


def dispatch(name: str, arguments: dict) -> str:
    """Execute a tool call and return a JSON string result for the model."""
    log.info("Tool call: %s(%s)", name, arguments)
    svc = get_service()
    try:
        if name == "search_rooms":
            # Lightweight room+rate list straight from the priced data.
            from app.reservations.service import _load_pricing, _load_room_ids  # noqa: PLC0415

            pricing = _load_pricing()
            rooms = []
            for rid in sorted(_load_room_ids()):
                rate = pricing.get(rid, {})
                rooms.append({"room_type_id": rid, "base_nightly": rate.get("base_nightly")})
            return _ok(rooms)

        if name == "create_reservation":
            res = svc.create(ReservationCreate(**arguments))

            try:
                send_reservation_confirmation(res)

                result = res.model_dump()
                result["email_sent"] = True

                return _ok(result)

            except Exception as exc:
                log.exception(
                    "Reservation %s was created but confirmation email failed",
                    res.confirmation_number,
                )

                result = res.model_dump()
                result["email_sent"] = False
                result["email_error"] = str(exc)

                return _ok(result)

        if name == "lookup_reservation":
            res = svc.get(arguments["confirmation_number"])
            return _ok(res.model_dump())

        if name == "modify_reservation":
            conf = arguments.pop("confirmation_number")
            res = svc.modify(conf, ReservationUpdate(**arguments))
            return _ok(res.model_dump())

        if name == "cancel_reservation":
            res = svc.cancel(arguments["confirmation_number"])
            return _ok(res.model_dump())

        return _err(f"Unknown tool '{name}'.")
    except NotFoundError as exc:
        return _err(str(exc))
    except ReservationError as exc:
        return _err(str(exc))
    except Exception as exc:  # noqa: BLE001 — return as data so the model can respond
        log.exception("Tool '%s' failed", name)
        return _err(f"Could not complete that request: {exc}")
