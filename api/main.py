"""FastAPI backend + browser mic UI for the ABC Hotel voice receptionist.

Run:
    uvicorn api.main:app --reload
Then open http://localhost:8000 in a browser.

Endpoints:
    GET  /                         -> the mic web UI (static page)
    GET  /healthz                  -> liveness
    GET  /readyz                   -> readiness (KB reachable)
    POST /v1/chat                  -> {session_id?, text} -> {reply, ...}
    POST /v1/voice                 -> multipart audio file -> {transcript, reply, audio_b64}
    GET  /v1/reservations/{conf}   -> reservation lookup (sample data)

Sessions are kept in-memory keyed by session_id (fine for a single-process MVP;
use Redis in production).
"""
from __future__ import annotations

import base64
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import get_settings
from app.logging_config import get_logger
from app.orchestrator import Receptionist
from app.reservations.factory import get_service
from app.reservations.models import Reservation, ReservationCreate, ReservationUpdate
from app.reservations.service import NotFoundError, ReservationError

log = get_logger(__name__)
app = FastAPI(title="ABC Hotel AI Receptionist", version="1.0.0")

# Optional Prometheus metrics at /metrics (production stack). Enabled with
# ENABLE_METRICS=true; the dependency is optional so the free default needs nothing.
if get_settings().enable_metrics:
    try:
        from prometheus_fastapi_instrumentator import Instrumentator

        Instrumentator().instrument(app).expose(app, endpoint="/metrics")
        log.info("Prometheus metrics enabled at /metrics")
    except Exception:  # noqa: BLE001
        log.warning("ENABLE_METRICS=true but prometheus-fastapi-instrumentator is not installed")

# --- In-memory session store: session_id -> Receptionist ---
_SESSIONS: dict[str, Receptionist] = {}


def _get_bot(session_id: str | None) -> tuple[str, Receptionist]:
    sid = session_id or uuid.uuid4().hex
    if sid not in _SESSIONS:
        _SESSIONS[sid] = Receptionist(max_history_turns=get_settings().max_history_turns)
    return sid, _SESSIONS[sid]


# --------------------------------------------------------------------------- DTOs
class ChatRequest(BaseModel):
    text: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    intent: str
    domain: str
    escalated: bool
    escalation_reason: str


# ------------------------------------------------------------------------- routes
@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # Constructing the RAG engine confirms the KB collection exists.
    from app.rag.engine import RagEngine

    try:
        RagEngine()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, f"knowledge base not ready: {exc}") from exc
    return {"status": "ready"}


@app.post("/v1/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    if not req.text.strip():
        raise HTTPException(422, "text must not be empty")
    sid, bot = _get_bot(req.session_id)
    result = bot.handle(req.text)
    return ChatResponse(
        session_id=sid,
        reply=result.reply,
        intent=result.intent.value,
        domain=result.domain.value,
        escalated=result.escalated,
        escalation_reason=result.escalation_reason.value,
    )

@app.post("/v1/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
) -> dict:
    """Accept audio and return the transcript immediately."""

    from app.services.stt import transcribe_wav_bytes

    raw = await audio.read()

    if not raw:
        raise HTTPException(
            422,
            "No audio was received. Please record and try again.",
        )

    transcript = transcribe_wav_bytes(raw)

    if not transcript:
        raise HTTPException(
            422,
            "I couldn't make out any speech in that recording.",
        )

    return {
        "transcript": transcript,
    }

@app.post("/v1/voice")
async def voice(
    audio: UploadFile = File(...),
    session_id: str | None = Form(default=None),
) -> dict:
    """Accept a recorded audio file, transcribe, reply, and return spoken audio."""
    from app.services import tts
    from app.services.stt import transcribe_wav_bytes

    raw = await audio.read()
    if not raw:
        raise HTTPException(422, "No audio was received. Please record and try again.")

    transcript = transcribe_wav_bytes(raw)
    if not transcript:
        raise HTTPException(
            422,
            "I couldn't make out any speech in that recording — it may have been "
            "silent. Check your microphone input device and try again.",
        )

    sid, bot = _get_bot(session_id)
    result = bot.handle(transcript)
    wav = tts.synthesize(result.reply)

    return {
        "session_id": sid,
        "transcript": transcript,
        "reply": result.reply,
        "intent": result.intent.value,
        "domain": result.domain.value,
        "escalated": result.escalated,
        "audio_b64": base64.b64encode(wav).decode("ascii") if wav else "",
    }


@app.get("/v1/reservations", response_model=list[Reservation])
def list_reservations() -> list[Reservation]:
    """All reservations (newest first) — powers the dashboard table."""
    return get_service().list_all()


@app.get("/v1/rooms")
def list_rooms() -> list[dict]:
    """Room types joined with their nightly rates — powers the Rooms view."""
    from app.services.catalog import list_rooms as _list_rooms

    return _list_rooms()


@app.get("/v1/stats")
def stats() -> dict:
    """Computed dashboard analytics derived from the live reservation store."""
    from app.services.stats import dashboard_stats

    return dashboard_stats()


@app.post("/v1/reservations", response_model=Reservation, status_code=201)
def create_reservation(body: ReservationCreate) -> Reservation:
    try:
        return get_service().create(body)
    except ReservationError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/v1/reservations/{conf}", response_model=Reservation)
def get_reservation(conf: str) -> Reservation:
    try:
        return get_service().get(conf)
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.patch("/v1/reservations/{conf}", response_model=Reservation)
def modify_reservation(conf: str, body: ReservationUpdate) -> Reservation:
    try:
        return get_service().modify(conf, body)
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ReservationError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.delete("/v1/reservations/{conf}", response_model=Reservation)
def cancel_reservation(conf: str) -> Reservation:
    """Cancel a reservation (idempotent). Returns the cancelled record."""
    try:
        return get_service().cancel(conf)
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


# --------------------------------------------------------------------- frontend
# Two front-ends are supported:
#   1. The compiled React dashboard in api/static_app/ (built via `npm run build`
#      in frontend/). This is the enterprise UI and is served when present.
#   2. A zero-build fallback page at api/static/index.html (works with no Node
#      toolchain), used when the SPA hasn't been built.
_STATIC_DIR = Path(__file__).parent / "static"
_SPA_DIR = Path(__file__).parent / "static_app"
_SPA_INDEX = _SPA_DIR / "index.html"

if (_SPA_DIR / "assets").is_dir():
    # Hashed JS/CSS bundles. Mounted under /assets to match Vite's output.
    app.mount("/assets", StaticFiles(directory=_SPA_DIR / "assets"), name="assets")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the compiled React dashboard if built, else the fallback page."""
    if _SPA_INDEX.exists():
        return HTMLResponse(_SPA_INDEX.read_text(encoding="utf-8"))
    return HTMLResponse((_STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/favicon.svg", include_in_schema=False)
def favicon() -> FileResponse:
    icon = _SPA_DIR / "favicon.svg"
    if not icon.exists():
        raise HTTPException(404, "favicon not found")
    return FileResponse(icon)
