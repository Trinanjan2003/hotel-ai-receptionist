  # Frontend — Tech Stack & Rationale

The web console (`frontend/`) is the enterprise dashboard for the AI Voice
Receptionist. This document explains **what** each technology is, **why** it was
chosen over the alternatives, and **how** the pieces fit together. It complements
[`frontend/README.md`](../frontend/README.md) (which covers commands) and
[`docs/DESIGN.md`](DESIGN.md) (the backend design).

## Contents
1. [Goals that drove the choices](#1-goals)
2. [The stack at a glance](#2-the-stack-at-a-glance)
3. [Each technology & why](#3-each-technology--why)
4. [How it connects to the backend](#4-how-it-connects-to-the-backend)
5. [Architecture & folder layout](#5-architecture--folder-layout)
6. [Design system: theming, glass, motion](#6-design-system)
7. [Build, output & how FastAPI serves it](#7-build-output--serving)
8. [Accessibility & responsiveness](#8-accessibility--responsiveness)
9. [Trade-offs & what we deliberately did *not* use](#9-trade-offs)

---

## 1. Goals

Five requirements shaped every decision:

| Goal | Consequence |
|------|-------------|
| **Enterprise look** (CrowdStrike / Datadog / Linear / Vercel tier) | Real design system, dark/light, glassmorphism, motion, charts — not a template. |
| **Stays free & local** | No paid SaaS UI services, no telemetry, no CDN lock-in; all open-source. |
| **One artifact, one server** | Compiles to static files that the *existing* FastAPI process serves — no second runtime to deploy. |
| **Works on a modest laptop / Windows** | Pure client-side SPA; the build needs only Node, the runtime needs nothing extra. |
| **Maintainable** | TypeScript end-to-end, typed API client, component primitives owned in-repo. |

---

## 2. The stack at a glance

| Layer | Choice | One-line reason |
|-------|--------|-----------------|
| Build tool | **Vite 5** | Instant dev server + fast, tree-shaken production builds. |
| Language | **TypeScript 5** | Type safety across UI ↔ API contract. |
| UI library | **React 18** | Ubiquitous, huge ecosystem, the substrate shadcn/Radix expect. |
| Styling | **TailwindCSS 3** | Token-driven utility CSS; themes via CSS variables. |
| Components | **shadcn-style + Radix UI** | Accessible primitives we **own** in-repo, not a black-box kit. |
| Animation | **Framer Motion 11** | Declarative, layout-aware animations with a tiny mental model. |
| Charts | **Recharts 2** | Composable React charts, themeable via our CSS variables. |
| Icons | **lucide-react** | Clean, consistent, tree-shakeable icon set. |
| Class utils | **clsx + tailwind-merge** | Safe conditional + de-duplicated Tailwind classes. |

Everything is MIT/ISC-licensed and free.

---

## 3. Each technology & why

### Vite (build tool & dev server)
**What:** a modern bundler/dev server using native ES modules in dev and Rollup
for production.
**Why:** sub-second hot reload while building the UI, and a small, code-split
production bundle. Its dev **proxy** lets the frontend call `/v1/*` and have it
forwarded to FastAPI on `:8000`, so dev mirrors production exactly.
**Alternative considered:** Create React App (deprecated, slow) and Next.js.
Next was rejected on purpose — see [§9](#9-trade-offs).

### TypeScript
**What:** typed JavaScript.
**Why:** the UI mirrors backend Pydantic models (`Reservation`, `Room`, `Stats`).
Typing the API client (`src/lib/api.ts`) means a field rename on the server
surfaces as a compile error, not a runtime blank screen. The build runs
`tsc -b` before bundling, so type errors fail the build.

### React 18
**What:** the component runtime.
**Why:** it's the lingua franca that shadcn, Radix, Recharts, and Framer Motion
all target — choosing it unlocks the rest of the ecosystem with zero glue. The
app is a small, self-contained SPA, so React's client rendering is the simplest
correct model (no server-rendering needed for an internal console).

### TailwindCSS
**What:** utility-first CSS framework.
**Why:** it makes a consistent design system enforceable — spacing, color, radius,
and typography all come from one config. Crucially, our **theme is driven by CSS
custom properties** (`--background`, `--primary`, …) that Tailwind reads via
`hsl(var(--x))`. Flipping a single `.dark` class on `<html>` reskins the entire
app, including charts, with no JS re-render. This is exactly how shadcn theming
works, which is why the two compose cleanly.

### shadcn-style components on Radix UI
**What:** Radix UI provides **unstyled, accessible** primitives (dialog, select,
tooltip, label, dropdown). "shadcn" is the convention of copying lightly-styled
versions of those primitives **into your own repo** rather than installing a
component library.
**Why:**
- **Accessibility for free** — Radix handles focus trapping, keyboard nav, ARIA
  roles, and screen-reader semantics that are painful to get right by hand.
- **We own the code** — the components live in `src/components/ui/`. No version
  lock-in, no fighting a kit's opinions; we restyle by editing the file.
- **Consistency** — every interactive surface (the reservation detail dialog, the
  room-type select, tooltips on the topbar) behaves identically and accessibly.
**Alternative considered:** MUI / Ant Design — heavier, harder to make *not* look
like "default MUI", and they fight Tailwind.

### Framer Motion
**What:** an animation library for React.
**Why:** "smooth animations" was an explicit requirement. Framer Motion gives:
- `AnimatePresence` for enter/exit (view transitions, dialog, mobile drawer);
- `layoutId` for the **shared-element** sliding active-nav indicator;
- spring physics for the drawer and hover lifts;
- staggered reveals for cards/table rows.
It's declarative — animations are props, not imperative timelines — which keeps
the components readable.

### Recharts
**What:** a charting library built from composable React components.
**Why:** "interactive charts" requirement. Because each chart is JSX, we feed it
the **same theme CSS variables** the rest of the app uses, so charts recolor
correctly in dark/light mode and use custom glass tooltips. It covers the three
chart types we need (bar, area, donut) with one dependency.
**Alternative considered:** Chart.js (canvas, imperative, harder to theme to our
variables) and D3 (powerful but far more code for standard charts).

### lucide-react, clsx, tailwind-merge
- **lucide-react** — a single, visually-consistent icon set; tree-shaken so only
  used icons ship.
- **clsx** — ergonomic conditional class names.
- **tailwind-merge** — resolves conflicting Tailwind classes (e.g. a base
  `px-4` overridden by a prop's `px-2`) so component variants compose safely.
These three power the `cn()` helper and the `class-variance-authority` variants
in `button.tsx` / `badge.tsx`.

---

## 4. How it connects to the backend

The UI is a thin, typed client over the existing FastAPI endpoints — **no new
data sources, no mock data.** Everything on screen is derived from the live store.

| UI area | Endpoint(s) | Notes |
|---------|-------------|-------|
| Overview KPIs + charts | `GET /v1/stats` | Computed in `app/services/stats.py` from real reservations. |
| Reservations table + detail | `GET /v1/reservations`, `DELETE /v1/reservations/{conf}` | Cancel is a live mutation. |
| Rooms & Rates | `GET /v1/rooms` | Room catalog joined with pricing. |
| AI Assistant (chat) | `POST /v1/chat` | Returns reply + intent/domain/escalation. |
| AI Assistant (voice) | `POST /v1/voice` | Multipart audio → transcript + reply + spoken WAV. |
| Health pill | `GET /healthz` | Polled every 15s for the online/offline indicator. |

All requests go through one typed module, `src/lib/api.ts`, which centralises
error handling (`ApiError`) and the request/response types. The `useAsync` hook
(`src/lib/use-async.ts`) wraps loading/error/reload state for the views.

---

## 5. Architecture & folder layout

```
frontend/src/
├── App.tsx                 # shell: sidebar + topbar + animated view router
├── main.tsx                # React root, wraps app in ThemeProvider
├── index.css               # Tailwind layers + CSS-variable design tokens
├── components/
│   ├── theme-provider.tsx  # dark/light state, persisted + system-aware
│   ├── layout/
│   │   ├── sidebar.tsx     # primary nav (shared-element active indicator)
│   │   └── topbar.tsx      # title, search, health pill, theme toggle
│   ├── dashboard/
│   │   ├── stat-card.tsx   # KPI card with corner glow + delta
│   │   ├── charts.tsx      # Recharts bar / area / donut (theme-aware)
│   │   └── states.tsx      # error + empty states
│   └── ui/                 # shadcn-style Radix primitives (owned in-repo)
├── views/
│   ├── overview.tsx        # KPIs + charts
│   ├── reservations.tsx    # searchable table + detail dialog + cancel
│   ├── rooms.tsx           # room catalog grid
│   └── assistant.tsx       # chat + push-to-talk voice
└── lib/
    ├── api.ts              # typed fetch client + DTO types
    ├── use-async.ts        # loading/error/reload hook
    └── utils.ts            # cn(), currency/date/number formatters
```

**Why this shape:** primitives (`ui/`) are dumb and reusable; `dashboard/`
components are domain-flavoured but view-agnostic; `views/` compose them and own
data fetching. Navigation is simple local state in `App.tsx` (an internal console
with four areas doesn't need a router dependency — see [§9](#9-trade-offs)).

---

## 6. Design system

### Theming (dark + light)
Both palettes are defined once as HSL CSS variables in `index.css` — a `:root`
block (light) and a `.dark` block (dark). Tailwind colors map to those variables,
so components reference semantic names (`bg-card`, `text-muted-foreground`) and
never hard-code a hex. `ThemeProvider` toggles the `.dark` class on `<html>`,
persists the choice to `localStorage`, and falls back to the OS
`prefers-color-scheme`.

### Glassmorphism
Two utility classes — `.glass` and `.glass-strong` — apply
`backdrop-filter: blur() saturate()` over a translucent surface with a hairline
border. Used on the sidebar, topbar, cards, dialogs, and popovers where layering
reads well. Applied *where appropriate*, not everywhere (dense tables stay solid
for legibility).

### Motion
Centralised patterns: page transitions and dialogs via `AnimatePresence`; the
active-nav pill via `layoutId="nav-active"`; KPI/card entrances via staggered
variants; the mic button's recording state via a `pulse-ring` keyframe. Durations
are short (0.2–0.4s) to feel responsive, not flashy.

### Typography
**Inter** (variable font, loaded from rsms.me with a system-font fallback),
tabular numerals for figures, and a tight tracking on headings — the clean,
data-dense look of Linear/Vercel.

---

## 7. Build, output & serving

- `npm run build` runs `tsc -b` (type-check) then `vite build`.
- Output goes to **`api/static_app/`** (configured in `vite.config.ts`), split
  into `react`, `motion`, `charts`, and app chunks for cacheable, parallel loads.
- **FastAPI serves it**: `api/main.py` mounts `/assets` and returns
  `static_app/index.html` at `/`. If `static_app/` is absent (SPA not built), it
  **falls back** to the zero-build `api/static/index.html`, so there is always a
  working UI.
- **Docker**: a `node:20-slim` build stage compiles the SPA and copies the result
  into the Python image — so the container ships the dashboard with no Node at
  runtime.

The result: one deployable process. The same `uvicorn api.main:app` that serves
the API also serves the dashboard, on the same origin (which is why the API
client uses plain relative paths and needs no CORS config in production).

---

## 8. Accessibility & responsiveness

- **Radix primitives** provide ARIA roles, focus management, and keyboard
  operation for dialog/select/tooltip out of the box.
- Global `:focus-visible` ring (in `index.css`) makes keyboard focus obvious.
- Semantic landmarks (`<header>`, `<nav aria-label>`, `<main>`), `aria-current`
  on the active nav item, and `aria-label`s on icon-only buttons.
- Color tokens are tuned for contrast in both themes; status is never conveyed by
  color alone (icons + text accompany badges).
- **Responsive**: a persistent sidebar on `lg+` collapses to an animated drawer on
  mobile; tables reflow to stacked cards; charts use `ResponsiveContainer`.
- Motion is purposeful and brief; durations stay low to respect users sensitive to
  movement.

---

## 9. Trade-offs

**Why not Next.js?** The receptionist backend is **FastAPI**. Adding Next would
mean a second runtime (Node) to deploy and a reverse-proxy or API split, which
contradicts the "one artifact, one server" goal. SSR/SEO are irrelevant for an
internal operations console. A Vite SPA served *by FastAPI* is simpler and keeps
the project single-process.

**Why no router library (React Router)?** The console has four top-level views and
no deep-linking/URL-state requirements. Local state in `App.tsx` is enough and
saves a dependency; a router can be added later if shareable URLs are needed.

**Why no data-fetching library (React Query/SWR)?** The data is small and mostly
read-once-per-view. A ~30-line `useAsync` hook covers loading/error/refetch
without another dependency. For heavier caching/invalidation needs, React Query
would be the natural upgrade.

**Why copy components instead of installing a kit?** Owning the ~10 primitives in
`src/components/ui/` means full control of styling and zero version lock-in, at
the cost of a little upfront code. For a bespoke enterprise look, that control is
the point.

**Bundle size.** Recharts is the largest dependency (~150 KB gzipped, in its own
chunk). It's only parsed when a chart-bearing view renders, and it's the cleanest
way to get themeable interactive charts — an accepted trade for this UI.

---

See also: [`frontend/README.md`](../frontend/README.md) (commands & dev workflow),
[`docs/SETUP.md`](SETUP.md) (full setup incl. building the dashboard), and
[`docs/DESIGN.md`](DESIGN.md) (backend architecture).
