# ABC Hotel — Receptionist Console (frontend)

The enterprise dashboard for the AI Voice Receptionist: an operations console
with live booking analytics, a reservations table, a rooms & rates catalog, and
the AI assistant (chat + push-to-talk voice).

**Stack:** Vite · React 18 · TypeScript · TailwindCSS · shadcn-style Radix
primitives · Framer Motion · Recharts · lucide-react. Dark/light themes,
glassmorphism, fully responsive, keyboard-accessible.

> **Why these technologies?** See [`../docs/FRONTEND.md`](../docs/FRONTEND.md) for
> the full rationale — what each library does, why it was chosen over the
> alternatives, the design system, and the trade-offs (e.g. why not Next.js).

## Develop

The dev server proxies `/v1`, `/healthz`, `/readyz` to the FastAPI backend on
`:8000`, so run both:

```bash
# terminal 1 — backend
uvicorn api.main:app --reload

# terminal 2 — frontend (hot reload)
cd frontend
npm install
npm run dev          # http://localhost:5173
```

## Build (production)

```bash
cd frontend
npm run build        # outputs to ../api/static_app
```

FastAPI then serves the compiled SPA at `/` automatically (see `api/main.py`).
After building, just run `uvicorn api.main:app` and open <http://localhost:8000>
— no Node process needed at runtime. The Docker image builds this for you in a
Node stage.

> If `api/static_app/` is absent (SPA not built), the backend falls back to the
> zero-build page at `api/static/index.html`, so the app always has a UI.

## Structure

```
frontend/src/
├── App.tsx                 # shell: sidebar + topbar + animated view router
├── components/
│   ├── theme-provider.tsx  # dark/light, persisted + system-aware
│   ├── layout/             # sidebar, topbar (theme toggle, health pill)
│   ├── dashboard/          # StatCard, charts (Recharts), states
│   └── ui/                 # shadcn-style primitives (button, card, dialog…)
├── views/                  # overview, reservations, rooms, assistant
└── lib/                    # api client, useAsync hook, utils
```
