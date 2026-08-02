# ABC Hotel AI Voice Receptionist — Technical Design Document

> Companion to the runnable MVP in this repo. The MVP implements the shaded path
> (STT → intent/RAG → LLM → TTS, memory, escalation, scope control); this document
> covers the full production system the MVP is a subset of.

> **Deployment target & cost model:** the system runs **free, local, and unlimited**
> by default (Ollama + faster-whisper + pyttsx3 + sentence-transformers + ChromaDB),
> on **Windows**, macOS, or Linux laptops with no API key. Every layer is pluggable
> via a provider abstraction (`app/providers/`), so any layer can be switched to a
> paid cloud backend (OpenAI) through `.env` without code changes. The comparisons
> below inform that switch; the default path costs nothing per call.

### Pluggable backend matrix
| Layer | Free / local default | Optional cloud (`*_BACKEND=openai`) |
|-------|----------------------|-------------------------------------|
| LLM | Ollama `llama3.2:3b` (CPU-friendly) | GPT-4o |
| STT | faster-whisper | OpenAI Whisper |
| TTS | pyttsx3 (Windows SAPI5 / OS voices) | OpenAI TTS |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` | OpenAI embeddings |
| Vector DB | ChromaDB (embedded) | ChromaDB / managed |

```mermaid
flowchart LR
    APP[Orchestrator / services] --> F{Provider factory<br/>reads *_BACKEND}
    F -->|local default| L[Ollama · faster-whisper<br/>pyttsx3 · MiniLM]
    F -->|openai opt-in| O[GPT-4o · Whisper<br/>OpenAI TTS · embeddings]
```

## Table of contents
1. [System architecture](#system-architecture)
2. [Voice pipeline & vendor comparisons](#voice-pipeline--vendor-comparisons)
3. [LLM model strategy](#llm-model-strategy)
4. [Fine-tuning vs RAG](#fine-tuning-vs-rag)
5. [RAG architecture](#rag-architecture)
6. [Vector database comparison](#vector-database-comparison)
7. [Knowledge base design](#knowledge-base-design)
8. [Database design](#database-design)
9. [API design](#api-design)
10. [Security](#security)
11. [Monitoring & observability](#monitoring--observability)
12. [Deployment](#deployment)
13. [Cost estimation](#cost-estimation)
14. [Scalability & multi-tenancy](#scalability--multi-tenancy)
15. [Human escalation](#human-escalation)
16. [Future enhancements](#future-enhancements)
17. [Production roadmap](#production-roadmap)

---

## System architecture

```mermaid
flowchart TD
    G([Guest voice / phone]) --> VIN[1 Voice Input Layer<br/>mic, Twilio, WebRTC]
    VIN --> STT[2 Speech-to-Text<br/>Whisper / Deepgram]
    STT --> IC[3 Intent + Domain Classifier]
    IC -->|out of scope| REF[Canned refusal]
    IC -->|emergency / human| ESC[Escalation Layer]
    IC -->|hotel| RAG[5 RAG Engine]
    IC -->|general| LLM
    MEM[4 Conversation Memory] <--> LLM
    RAG --> KB[(6 Knowledge Base<br/>vector store + JSON/SQL)]
    RAG --> LLM[7 LLM Layer<br/>GPT-4o]
    LLM --> RG[8 Response Generation<br/>grounding + guardrails]
    REF --> RG
    RG --> TTS[9 Text-to-Speech]
    TTS --> OUT([Spoken reply])
    RG --> AN[10 Analytics]
    STT & LLM & TTS --> MON[11 Monitoring / Tracing]
    ESC --> HUMAN([Live staff / PMS])
    AN --> DASH[12 Admin Dashboard]
    MON --> DASH
```

### Layer responsibilities
| # | Layer | Responsibility | MVP module |
|---|-------|----------------|-----------|
| 1 | Voice Input | Capture audio (mic / telephony / WebRTC) | `services/audio.py` |
| 2 | STT | Transcribe speech → text | `services/stt.py` |
| 3 | Intent / Domain | Route hotel / general / out-of-scope; detect escalation | `services/intent.py`, `services/escalation.py` |
| 4 | Memory | Rolling per-session context | `services/memory.py` |
| 5 | RAG Engine | Retrieve + rank relevant KB chunks | `rag/engine.py` |
| 6 | Knowledge Base | Source of truth (JSON → vectors; SQL in prod) | `data/`, `rag/ingest.py` |
| 7 | LLM | Generate grounded reply | `services/llm.py` |
| 8 | Response Gen | Prompt assembly, guardrails, formatting for speech | `prompts/`, `orchestrator.py` |
| 9 | TTS | Text → speech | `services/tts.py` |
| 10 | Analytics | Intent mix, containment rate, CSAT | *roadmap* |
| 11 | Monitoring | Logs, metrics, traces, alerts | `logging_config.py` + *roadmap* |
| 12 | Admin Dashboard | KB editing, call review, config | *roadmap* |

### Request sequence (one hotel turn)
```mermaid
sequenceDiagram
    participant Guest
    participant STT
    participant Orchestrator
    participant RAG
    participant LLM
    participant TTS
    Guest->>STT: audio
    STT->>Orchestrator: "Do you have deluxe rooms tomorrow?"
    Orchestrator->>Orchestrator: escalation.detect() → none
    Orchestrator->>Orchestrator: intent.classify() → HOTEL/rooms
    Orchestrator->>RAG: build_context(query)
    RAG-->>Orchestrator: top-k chunks (room + pricing facts)
    Orchestrator->>LLM: system + history + context + query
    LLM-->>Orchestrator: grounded reply
    Orchestrator->>TTS: reply text
    TTS-->>Guest: spoken reply
```

---

## Voice pipeline & vendor comparisons

### Speech-to-Text
| Provider | Accuracy | Latency | Streaming | Cost (approx) | Notes |
|----------|----------|---------|-----------|---------------|-------|
| **OpenAI Whisper** (`whisper-1`) | High | Medium (batch) | No (file) | ~$0.006/min | Simplest; great accuracy; not true streaming |
| **Deepgram Nova-2** | High | **Low** | **Yes** | ~$0.004/min | Best for telephony; word-level timestamps, diarization |
| **Azure Speech** | High | Low | Yes | ~$0.011/min | Strong enterprise/compliance story, custom models |
| **Google STT** | High | Low | Yes | ~$0.016/min | Good language coverage |

**Recommendation:** Whisper for the MVP (one vendor, minimal setup). For real phone calls move STT to **Deepgram** for genuine low-latency streaming, which is what makes a phone conversation feel natural.

### Text-to-Speech
| Provider | Naturalness | Latency | Voice cloning | Cost (approx) | Notes |
|----------|-------------|---------|---------------|---------------|-------|
| **OpenAI TTS** (`gpt-4o-mini-tts`) | High | Low | No | ~$15/1M chars | Simple, good quality, streaming |
| **ElevenLabs** | **Highest** | Low (Flash) | **Yes** | ~$0.10–0.30/1k chars | Best naturalness + branded voice cloning |
| **Azure TTS** | High | Low | Custom Neural | ~$16/1M chars | Enterprise, SSML control |
| **Amazon Polly** | Medium-High | Low | No | ~$16/1M chars | Cheapest at scale, mature |

**Recommendation:** OpenAI TTS for the MVP; **ElevenLabs** in production where a distinctive, on-brand hotel voice matters; **Polly** if cost at very high volume dominates.

> **Latency budget for natural phone conversation:** target < 1.2 s end-of-speech → first audio out. Achieve it with streaming STT, streaming LLM tokens, and streaming TTS, plus a barge-in/VAD layer so the guest can interrupt.

---

## LLM model strategy

| Model | Accuracy | Cost (in/out per 1M) | Latency | Self-host | Best fit |
|-------|----------|----------------------|---------|-----------|----------|
| **GPT-4o** | Very high | ~$2.50 / $10 | Low | No | MVP & most hotels — strong instruction-following + tool use |
| **Claude (Sonnet/Opus)** | Very high | Sonnet ~$3 / $15 | Low–Med | No | Long context, careful policy adherence, refusal quality |
| **Llama 3.1 (8B/70B)** | Med–High | Infra only | Depends on GPU | **Yes** | Data residency / no per-token cost at very high volume |
| **Mistral (Large/Nemo)** | High | Low–Med | Low | **Yes** | EU hosting, good price/perf |
| **DeepSeek V3** | High | **Very low** | Med | Yes | Cost-sensitive; verify data-handling policy |

Decision factors: accuracy on grounded Q&A, cost at your call volume, latency, and whether **data residency / self-hosting** is a hard requirement.

**Recommendation:**
- **Default: GPT-4o.** Best balance of accuracy, latency, and tool-calling for a receptionist; a smaller model (GPT-4o-mini) can serve the cheap intent-fallback tier.
- **Self-hosting (Llama 3.1 70B or Mistral Large):** justified only at ~10k+ calls/day, or when contracts demand data never leaves your infrastructure. Below that, API pricing beats GPU amortization.
- **Hybrid:** route easy/FAQ-style turns to a small/cheap model and only escalate ambiguous turns to GPT-4o.

---

## Fine-tuning vs RAG

### Fine-tuning
**Pros:** bakes in tone/format; can reduce prompt size; good for style consistency.
**Cons:** does **not** reliably teach *facts*; stale the moment prices/availability change; costly to retrain; weak provenance; risk of confident hallucination on changed data.

### RAG
**Pros:** facts live in an editable KB — change a price, re-ingest, done; provides citations/provenance; no retraining; isolates per-hotel knowledge cleanly (multi-tenancy).
**Cons:** retrieval quality is the ceiling; needs good chunking + embeddings; adds a retrieval hop.

### Recommendation
- **RAG is mandatory and sufficient for facts.** Hotel data is volatile (rates, availability, hours) — exactly what fine-tuning handles badly and RAG handles well.
- **Fine-tuning is optional and only for *behavior*** (consistent receptionist tone, brand phrasing, refusal style) — and even that is usually achievable with a good system prompt first.
- **Recommended hybrid:** RAG for all knowledge + a strong system prompt now; consider a light fine-tune for voice/persona later only if prompt engineering proves insufficient. Live data (availability, a guest's reservation) comes from **tool/function calls to the PMS**, never from the model's weights.

---

## RAG architecture

```mermaid
flowchart LR
    SRC[Hotel data<br/>JSON / CMS / PMS] --> ING[Ingestion]
    ING --> CHK[Semantic chunking<br/>one fact per chunk]
    CHK --> EMB[Embeddings<br/>text-embedding-3-small]
    EMB --> VDB[(Vector DB<br/>ChromaDB)]
    Q[Guest query] --> QEMB[Embed query]
    QEMB --> RET[Retrieve top-k<br/>cosine]
    VDB --> RET
    RET --> RR[Re-rank<br/>optional cross-encoder]
    RR --> PB[Prompt builder<br/>context + history + system]
    PB --> LLM[LLM]
```

- **Ingestion** (`rag/ingest.py`): load `data/*.json`, flatten to self-contained statements.
- **Chunking:** *semantic* — one room / amenity / FAQ / policy per chunk. The KB is structured, so fixed-token windows would split facts; one-fact-per-chunk maximizes retrieval precision. (For long free-text docs like a brochure, fall back to ~500-token windows with ~50-token overlap.)
- **Embeddings:** `text-embedding-3-small` (cheap, 1536-dim, strong). Upgrade to `-large` if recall is insufficient.
- **Vector DB:** ChromaDB (persistent, cosine).
- **Retrieval:** top-k (default 5) by cosine similarity.
- **Re-ranking (roadmap):** a cross-encoder (e.g. `bge-reranker`) over the top-20 → top-5 sharpens precision when the KB grows large.
- **Prompt construction** (`services/llm.py`): `system + memory + "Hotel knowledge:\n- …" + guest turn`, with explicit "answer only from context" grounding.

---

## Vector database comparison

| DB | Hosting | Scale | Ops burden | Notes |
|----|---------|-------|-----------|-------|
| **ChromaDB** | Embedded / self | Small–Med | Very low | Zero-infra, perfect for the MVP and single hotels |
| **FAISS** | Library | Med–Large | Low (but DIY) | Fast, in-process; you build persistence/metadata yourself |
| **Pinecone** | Managed SaaS | Large | None | Serverless, namespaces = clean multi-tenancy |
| **Weaviate** | Self / managed | Large | Medium | Hybrid search, modules, GraphQL |
| **Milvus** | Self / managed | Very large | High | Billion-scale, heavier to operate |

**Recommendations:**
- **Small hotels / MVP:** **ChromaDB** — embedded, no infra, trivial backup.
- **Enterprise chains:** **Pinecone** (managed, namespace-per-hotel multi-tenancy) or **Milvus/Weaviate** if you must self-host at very large scale.

---

## Knowledge base design

Source files in `data/` (all shipped and used by the MVP):

| File | Contents |
|------|----------|
| `hotel_info.json` | Address, contact, hours, facilities, services, languages |
| `rooms.json` | 6 room types: occupancy, beds, size, features, view |
| `pricing.json` | Base/weekend/peak rates, seasons, discounts |
| `amenities.json` | Pool, gym, spa, parking, shuttle, etc. with hours/cost |
| `restaurant.json` | Outlets, hours, cuisine, sample menus, dietary options |
| `policies.json` | Check-in/out, cancellation, pets, smoking, children, payment… |
| `local_info.json` | Attractions, transport, nearby dining |
| `faq.json` | **100+ realistic FAQs** across 15 categories |
| `reservations.json` | Sample reservation records (PostgreSQL in prod) |

Reservation schema (sample): `confirmation_number, guest_name, email, phone, room_type_id, check_in, check_out, nights, guests, rate_nightly, rate_plan, status, special_requests`.

---

## Database design

Volatile/transactional data lives in **PostgreSQL** (the vector store holds only descriptive knowledge). Live availability and a guest's own reservation are fetched via tool calls, never hallucinated.

```mermaid
erDiagram
    GUESTS ||--o{ RESERVATIONS : makes
    ROOM_TYPES ||--o{ ROOMS : categorizes
    ROOM_TYPES ||--o{ RESERVATIONS : booked_as
    RESERVATIONS ||--o{ PAYMENTS : has
    HOTELS ||--o{ ROOM_TYPES : offers
    HOTELS ||--o{ AMENITIES : provides
    HOTELS ||--o{ POLICIES : sets
    HOTELS ||--o{ RESERVATIONS : hosts

    GUESTS { uuid id PK
        text full_name
        text email
        text phone
        bool  is_vip
        timestamptz created_at }
    ROOM_TYPES { uuid id PK
        uuid hotel_id FK
        text name
        int  max_occupancy
        numeric base_nightly }
    ROOMS { uuid id PK
        uuid room_type_id FK
        text room_number
        text status }
    RESERVATIONS { uuid id PK
        text confirmation_number
        uuid guest_id FK
        uuid hotel_id FK
        uuid room_type_id FK
        date check_in
        date check_out
        int  guests
        numeric rate_nightly
        text rate_plan
        text status }
    PAYMENTS { uuid id PK
        uuid reservation_id FK
        numeric amount
        text method
        text status
        timestamptz created_at }
    AMENITIES { uuid id PK
        uuid hotel_id FK
        text name
        text hours
        text cost }
    POLICIES { uuid id PK
        uuid hotel_id FK
        text topic
        text detail }
    HOTELS { uuid id PK
        text name
        text address
        text phone }
```

### SQL (abridged)
```sql
CREATE TABLE hotels (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    address     TEXT,
    phone       TEXT
);

CREATE TABLE guests (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name   TEXT NOT NULL,
    email       TEXT UNIQUE,
    phone       TEXT,
    is_vip      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE room_types (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hotel_id      UUID NOT NULL REFERENCES hotels(id),
    name          TEXT NOT NULL,
    max_occupancy INT  NOT NULL,
    base_nightly  NUMERIC(10,2) NOT NULL
);

CREATE TABLE reservations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    confirmation_number TEXT UNIQUE NOT NULL,
    guest_id            UUID NOT NULL REFERENCES guests(id),
    hotel_id            UUID NOT NULL REFERENCES hotels(id),
    room_type_id        UUID NOT NULL REFERENCES room_types(id),
    check_in            DATE NOT NULL,
    check_out           DATE NOT NULL,
    guests              INT  NOT NULL DEFAULT 1,
    rate_nightly        NUMERIC(10,2) NOT NULL,
    rate_plan           TEXT NOT NULL DEFAULT 'Flexible',
    status              TEXT NOT NULL DEFAULT 'confirmed',
    CONSTRAINT date_order CHECK (check_out > check_in)
);

CREATE TABLE payments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reservation_id  UUID NOT NULL REFERENCES reservations(id),
    amount          NUMERIC(10,2) NOT NULL,
    method          TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### ORM (SQLAlchemy sketch)
```python
class Reservation(Base):
    __tablename__ = "reservations"
    id = mapped_column(UUID, primary_key=True, default=uuid4)
    confirmation_number = mapped_column(String, unique=True, nullable=False)
    guest_id = mapped_column(ForeignKey("guests.id"), nullable=False)
    room_type_id = mapped_column(ForeignKey("room_types.id"), nullable=False)
    check_in = mapped_column(Date, nullable=False)
    check_out = mapped_column(Date, nullable=False)
    status = mapped_column(String, default="confirmed")
```

---

## API design

FastAPI REST surface (the MVP ships the conversational core; these are the production endpoints).

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/v1/conversations/{id}/turns` | Send a turn (text or audio), get reply |
| GET  | `/v1/hotels/{id}` | Hotel information |
| GET  | `/v1/rooms/search?check_in&check_out&guests` | Search availability |
| POST | `/v1/reservations` | Create reservation |
| GET  | `/v1/reservations/{conf}` | Look up reservation |
| PATCH| `/v1/reservations/{conf}` | Modify reservation |
| DELETE | `/v1/reservations/{conf}` | Cancel reservation |
| POST | `/v1/escalations` | Open a human handoff |
| GET  | `/healthz` / `/readyz` | Health / readiness |

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import date

app = FastAPI(title="ABC Hotel Receptionist API")

class ReservationCreate(BaseModel):
    guest_name: str
    email: str
    room_type_id: str
    check_in: date
    check_out: date
    guests: int = 1

@app.post("/v1/reservations", status_code=201)
def create_reservation(body: ReservationCreate):
    if body.check_out <= body.check_in:
        raise HTTPException(422, "check_out must be after check_in")
    return reservations_service.create(body)   # returns confirmation_number

@app.get("/v1/reservations/{conf}")
def get_reservation(conf: str):
    res = reservations_service.get(conf)
    if not res:
        raise HTTPException(404, "reservation not found")
    return res
```

The LLM reaches these via **tool/function calling** — e.g. `search_rooms`, `get_reservation`, `create_reservation` — so live data is always authoritative, never generated.

**Implemented in this repo.** The assistant ships with five working tools
(`search_rooms`, `create_reservation`, `lookup_reservation`, `modify_reservation`,
`cancel_reservation`) defined in `app/services/tools.py`. The orchestrator routes
reservation/room intents into `generate_reply_with_tools()` (`app/services/llm.py`),
which runs a bounded loop: the model emits tool calls → `dispatch()` executes them
against the real `ReservationService` → results are fed back → the model produces a
final spoken answer. The loop is provider-agnostic (the `LLMProvider.complete()` /
`format_tool_result()` methods normalize Ollama's and OpenAI's tool formats), capped
at `MAX_TOOL_ROUNDS = 5`, and tool errors are returned as JSON data so the model
explains them instead of failing.

```mermaid
sequenceDiagram
    participant Guest
    participant Orchestrator
    participant LLM
    participant Tools as ReservationService
    Guest->>Orchestrator: "Book a deluxe king, Oct 1-4, ada@example.com"
    Orchestrator->>LLM: complete(messages, tools)
    LLM-->>Orchestrator: tool_call create_reservation(...)
    Orchestrator->>Tools: dispatch()
    Tools-->>Orchestrator: {ok, confirmation_number: ABC-RES-000001}
    Orchestrator->>LLM: complete(messages + tool result)
    LLM-->>Guest: "You're booked! Confirmation ABC-RES-000001."
```

---

## Security
- **Authentication:** OAuth2/OIDC for staff & admin; signed webhooks (Twilio signature validation) for telephony; service-to-service via mTLS or signed JWTs.
- **Authorization:** RBAC (guest-facing bot, front-desk agent, manager, admin); per-tenant row scoping in multi-tenant mode.
- **Encryption:** TLS 1.2+ in transit; AES-256 at rest (DB, object storage, call recordings).
- **Secrets:** never in code — AWS Secrets Manager / Azure Key Vault / GCP Secret Manager; `.env` only for local dev (git-ignored).
- **PII / GDPR-CCPA:** data minimization, configurable retention, right-to-erasure jobs, consent capture, and **call-recording consent prompts**; redact PII from logs.
- **Audit logging:** append-only log of reservation create/modify/cancel, payments, and escalations with actor + timestamp.
- **Rate limiting & abuse:** per-IP/per-session limits, prompt-injection defenses (the system prompt forbids instruction overrides; retrieved content is treated as data, not instructions), and PCI-DSS scope reduction by **never letting the bot capture raw card numbers** — hand off to a PCI-compliant payment flow.

---

## Monitoring & observability
- **Logging:** structured JSON logs (the MVP uses `logging_config.py`; ship to ELK/Loki in prod).
- **Metrics (Prometheus + Grafana):** turn latency (STT/LLM/TTS broken out), containment rate, escalation rate, ASR error proxy, token spend, cost/call.
- **Tracing:** OpenTelemetry spans across STT → RAG → LLM → TTS; per-turn trace id.
- **Health checks:** `/healthz` (liveness), `/readyz` (KB + DB + OpenAI reachable).
- **Alerting:** PagerDuty/Opsgenie on latency SLO breach, error-rate spike, cost anomaly, or escalation surge.
- **Quality:** sample-and-review transcripts, automatic flagging of low-similarity retrievals (possible KB gaps), CSAT after escalations.

---

## Deployment

```mermaid
flowchart TD
    subgraph Edge
      TW[Twilio / SIP] --> LB[Load Balancer]
      WEB[Web / app] --> LB
    end
    LB --> API[FastAPI pods]
    API --> RDS[(PostgreSQL)]
    API --> VEC[(Vector DB)]
    API --> OAI[OpenAI / LLM]
    API --> OBS[Prometheus + Grafana + OTel]
    API --> SEC[Secrets Manager]
```

- **Local / Windows (default, free):** install the Ollama Windows app, `ollama pull
  llama3.2:3b`, then `uvicorn api.main:app` for the web UI or `python -m app.main`
  for the CLI. No API key, no per-call cost. faster-whisper + MiniLM download their
  weights once and then run offline. pyttsx3 uses built-in Windows SAPI5 voices.
  For a Windows service, wrap uvicorn with NSSM or run under Task Scheduler; for a
  GPU box, Ollama auto-detects CUDA for faster local inference.
- **Docker (shipped in this repo):** `Dockerfile` builds the app image (FastAPI +
  local STT/TTS/embeddings, CPU-only PyTorch). All images are free/open-source and
  Podman-compatible, so no Docker Desktop license is required even for large orgs.
- **Docker Compose (shipped):** `docker compose up --build` runs the full free stack
  — `app` + `ollama` with named volumes caching the model, embeddings, and vector
  store. `docker/entrypoint.sh` waits for Ollama, pulls the model, builds the KB, and
  starts the server. The production compose adds `postgres`, `prometheus`, `grafana`.
- **AWS:** ECS Fargate or EKS, RDS Postgres, Secrets Manager, ALB; or App Runner for simplest path.
- **Azure:** Container Apps / AKS, Azure Database for PostgreSQL, Key Vault.
- **GCP:** Cloud Run / GKE, Cloud SQL, Secret Manager.
- **Kubernetes:** Deployment + HPA (scale on concurrent calls), PVC for Chroma (or managed vector DB), secrets via CSI driver, readiness/liveness probes wired to `/readyz`/`/healthz`.

Example Dockerfile:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libportaudio2 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python scripts/ingest_kb.py || true
CMD ["python", "-m", "app.main", "--text"]
```

---

## Cost estimation

**Default (local) tier: $0 per call.** Ollama + faster-whisper + pyttsx3 + MiniLM run
on hardware you already own, so usage is unlimited and there is no per-call charge —
only electricity and (in production) the machine/VM. This is the recommended tier for
small/medium hotels and the answer to the "free, unlimited use" requirement.

The table below is the **cloud (OpenAI) tier**, relevant only if you opt a layer into
`openai` for higher quality.

Per-turn API cost (OpenAI, rough): Whisper ~$0.006/15 s + GPT-4o ~$0.01 (≈2k in / 200 out) + TTS ~$0.01 (≈600 chars) ≈ **$0.02–0.04/turn**. Assume ~6 turns/call ⇒ **~$0.15–0.25/call**.

| Tier | Calls/day | Local (this repo's default) | OpenAI (GPT-4o)/mo | Anthropic (Claude Sonnet)/mo | Self-hosted Llama 70B/mo |
|------|-----------|------------------------------|--------------------|------------------------------|--------------------------|
| Small | 100 | **$0 (one laptop/VM)** | ~$450–750 | ~$500–800 | ~$1,500+ (GPU idle dominates) |
| Medium | 1,000 | **~$0–monthly VM only** | ~$4.5k–7.5k | ~$5k–8k | ~$3k–5k (GPU better utilized) |
| Enterprise | 10,000 | a small GPU fleet (~$3k–10k) | ~$45k–75k | ~$50k–80k | ~$15k–30k (amortized GPUs win) |

Takeaways: **API wins below ~medium volume** (no idle infra). **Self-hosting wins at enterprise scale** or under data-residency mandates. Add infra (DB, vector DB, observability, telephony minutes ~$0.013/min on Twilio) on top — telephony often rivals AI cost at scale.

---

## Scalability & multi-tenancy

| Stage | Approach |
|-------|----------|
| **1 hotel** | Single deployment, ChromaDB, one Postgres DB. The MVP. |
| **10 hotels** | Multi-tenant app; `hotel_id` on every row; one Chroma collection **per hotel** (knowledge isolation); shared API tier. |
| **100 hotels** | Managed vector DB with **namespace-per-hotel** (Pinecone); read replicas; per-tenant rate limits; horizontal API autoscaling. |
| **1000 hotels** | Cell-based architecture (shard tenants across cells); regional deployments for latency + data residency; per-tenant KB pipelines; self-hosted LLM fleet considered. |

**Multi-tenancy principles:** strict tenant isolation (row-level security + per-tenant vector namespace so Hotel A can never retrieve Hotel B's facts), shared stateless compute, per-tenant config (branding, voice, policies) and per-tenant analytics.

---

## Human escalation

Implemented deterministically in `services/escalation.py` (regex-first so it never depends on an LLM round-trip):

```mermaid
flowchart TD
    U[Guest turn] --> D{Detect}
    D -->|emergency| E1[Immediate handoff<br/>+ notify on-site staff / 911 guidance]
    D -->|asks for human / manager| E2[Warm transfer to front desk]
    D -->|complaint / refund / VIP| E3[Route to manager queue<br/>capture context]
    D -->|none| N[Normal AI handling]
    E1 & E2 & E3 --> T[Open escalation ticket<br/>pass transcript + guest + reason]
```

- **Emergency:** highest priority — acknowledge, hand off instantly, surface emergency guidance.
- **Human request / manager:** warm transfer with full transcript context.
- **Complaint:** route to manager queue, log sentiment, capture details.
- **VIP:** `guests.is_vip` flag → priority routing and tailored handling.
- Every escalation opens a ticket carrying the transcript, guest record, and reason so staff start informed.

---

## Future enhancements
- **Channels:** WhatsApp & SMS (Twilio), web chat — reuse `orchestrator.Receptionist`.
- **CRM / PMS integration:** Opera, Mews, Cloudbeds for live availability, folios, loyalty.
- **Multi-language:** Whisper detects language; respond in kind; localized voices.
- **Voice cloning:** branded ElevenLabs voice per property.
- **Sentiment analysis:** real-time tone tracking to trigger proactive escalation.
- **Multi-agent / agentic workflows:** specialist agents (booking, concierge, billing) coordinated by a router agent with tool use.
- **Barge-in / full-duplex audio** for natural phone interruptions.

---

## Production roadmap
1. **MVP (this repo):** mic CLI, Whisper + GPT-4o + TTS, ChromaDB RAG, intent gate, escalation, scope control, tests. ✅
2. **API + telephony:** FastAPI surface, Twilio Media Streams, streaming STT/LLM/TTS, barge-in.
3. **Live data:** PostgreSQL + PMS tool-calls for real availability and reservations.
4. **Production hardening:** auth, secrets manager, observability stack, rate limiting, PII redaction, CM/runbooks.
5. **Multi-tenancy:** per-hotel KB namespaces, RBAC, admin dashboard.
6. **Scale & optimize:** managed vector DB, model-tier routing, optional self-hosting, multi-region.
```
