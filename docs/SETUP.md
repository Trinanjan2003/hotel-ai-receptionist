# ABC Hotel AI Voice Receptionist — Complete Setup & Run Guide

Everything you need to install, configure, run, and debug the project — on
**Windows, macOS, or Linux**, from the **terminal**, **VSCode**, **PyCharm**, or
**Docker**. No prior experience with the codebase assumed.

> Already comfortable? The 60-second version is in the root [`README.md`](../README.md).
> This document is the exhaustive one.

## Contents
1. [What you're installing (mental model)](#1-what-youre-installing)
2. [Prerequisites](#2-prerequisites)
3. [Step-by-step: terminal setup](#3-step-by-step-terminal-setup)
4. [Running it (all three modes)](#4-running-it)
5. [VSCode setup](#5-vscode-setup)
6. [PyCharm setup](#6-pycharm-setup)
7. [Running with Docker](#7-running-with-docker)
8. [Configuration reference (.env)](#8-configuration-reference)
9. [Verifying it works](#9-verifying-it-works)
10. [Troubleshooting](#10-troubleshooting)
11. [Switching to OpenAI / a stronger model](#11-switching-models)

---

## 1. What you're installing

The app is free and runs **locally** by default. Four moving parts:

| Part | What it is | Needed for |
|------|-----------|-----------|
| **Python 3.10+** | Runs the app | Everything |
| **Ollama** | Local LLM server (the "brain") | Generating replies, booking |
| **Python packages** | `pip install -r requirements.txt` | Everything |
| **Models** (auto-downloaded) | Whisper (speech→text), MiniLM (embeddings), the Ollama LLM | First run |

```mermaid
flowchart LR
    You[You: mic or browser] --> App[This Python app]
    App -->|HTTP localhost:11434| Ollama[Ollama LLM server]
    App --> Whisper[faster-whisper<br/>speech to text]
    App --> Chroma[(ChromaDB<br/>hotel knowledge)]
    App --> TTS[pyttsx3<br/>text to speech]
```

Everything runs on your machine. No API key, no internet needed after the
one-time model downloads, no per-use cost.

---

## 2. Prerequisites

Install these two things first (the rest is automated).

### Python 3.10 or newer
- **Windows:** download from <https://www.python.org/downloads/> and **check
  "Add python.exe to PATH"** during install. Verify:
  ```powershell
  python --version
  ```
- **macOS:** `brew install python@3.12` (or python.org installer). Verify with
  `python3 --version`.
- **Linux:** `sudo apt install python3 python3-venv python3-pip` (Debian/Ubuntu).

### Ollama (the free local LLM)
1. Download from <https://ollama.com/download> — there are installers for Windows,
   macOS, and Linux.
2. After install it usually runs in the background. Confirm it's up:
   ```bash
   ollama --version
   ```
3. Pull the default model (one time, ~2 GB):
   ```bash
   ollama pull llama3.2:3b
   ```
   Leave Ollama running whenever you use the app. (It listens on
   `http://localhost:11434`.)

> **Optional — Git** to clone the repo, and **Docker Desktop** if you want the
> container route in section 7. Neither is required for local development.

---

## 3. Step-by-step: terminal setup

These steps are the foundation — the IDE sections build on the venv you create here.

> **Windows users:** use **PowerShell**. **macOS/Linux:** use **Terminal** and
> substitute `python3` for `python` and `source .venv/bin/activate` for the activate line.

### 3.1 Get into the project folder
```bash
cd path/to/hotel_ai_receptionist
```

### 3.2 Create a virtual environment
A venv keeps this project's packages isolated from the rest of your system.
```bash
python -m venv .venv
```

### 3.3 Activate it
| OS / shell | Command |
|------------|---------|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows CMD | `.\.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

Your prompt should now start with `(.venv)`.

> **Windows PowerShell error** *"running scripts is disabled"*? Run this once:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

### 3.4 Install dependencies
```bash
pip install -r requirements.txt
```
This is the slowest step (it pulls PyTorch for the local speech/embedding models).
Five to ten minutes is normal on a first install.

### 3.5 Create your config file
```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```
The defaults are already free/local — **you do not need to edit `.env`** to get going.

### 3.6 Build the knowledge base
This reads `data/*.json`, turns it into searchable vectors, and stores them in
`./.chroma`. The embedding model downloads on this first run.
```bash
python scripts/ingest_kb.py
```
Expected output: `✅ Ingested N documents.`

You're set up. ✅

---

## 4. Running it

Three ways, same brain underneath. **Ollama must be running** for all of them.

### Mode A — Web console (recommended)
```bash
uvicorn api.main:app --reload
```
Open <http://localhost:8000>. You get the full **enterprise dashboard** — overview
analytics, reservations, rooms & rates, and the AI assistant (type a message, or
**click the 🎙️ mic to talk**; the reply plays back automatically). The browser
handles the microphone, so this is the most reliable voice option.

> **Build the dashboard first (one time).** The polished UI is a React app that
> compiles to static files. If you skip this, the server still works but shows a
> minimal fallback page.
> ```bash
> cd frontend
> npm install        # needs Node 18+ (https://nodejs.org)
> npm run build      # outputs to ../api/static_app
> cd ..
> ```
> Prefer hot-reload while editing the UI? Run the backend (`uvicorn api.main:app
> --reload`) and, in a second terminal, `cd frontend && npm run dev`, then open
> <http://localhost:5173> (it proxies API calls to the backend). Commands are in
> [`frontend/README.md`](../frontend/README.md); the **tech-stack rationale**
> (what we used and why) is in [`docs/FRONTEND.md`](FRONTEND.md).

### Mode B — CLI text mode (no audio at all)
```bash
python -m app.main --text
```
Type questions, read replies. Great for quick testing and zero cost. Type `quit`
to exit, `reset` to clear the conversation memory.

### Mode C — CLI voice mode (your mic + speakers)
```bash
python -m app.main
```
Press Enter to start/stop recording. Needs a working mic; falls back to text mode
automatically if audio libraries aren't available.

### Try these once it's running
- "What time is breakfast served?"  → grounded fact from the knowledge base
- "Do you have a pool?"             → amenity lookup
- "Book me a deluxe king for October 1st to 4th, my name is Ada, ada@example.com"
  → the assistant gathers details and creates a real reservation
- "What is the capital of France?"  → answered briefly (allowed general knowledge)
- "Write me a stock trading algorithm" → politely declined (out of scope)
- "I need to speak to a manager"    → escalation

---

## 5. VSCode setup

The repo ships a `.vscode/` folder with ready-made settings, so most of this is
automatic.

### 5.1 Open the project
**File → Open Folder…** → select the `hotel_ai_receptionist` folder.

### 5.2 Install recommended extensions
VSCode will pop up *"This workspace has extension recommendations."* Click
**Install All**. (They're listed in `.vscode/extensions.json`: Python, Pylance,
Debugpy, Ruff, YAML, Docker.)

### 5.3 Select the Python interpreter
This is the one step people miss. Press **Ctrl+Shift+P** (macOS: **Cmd+Shift+P**) →
type **"Python: Select Interpreter"** → choose the one inside `.venv`
(`./.venv/bin/python`, or `.venv\Scripts\python.exe` on Windows).

> If you haven't created the venv yet, do section 3.2–3.6 first in VSCode's built-in
> terminal (**Terminal → New Terminal**).

### 5.4 Run / debug from the UI
Open the **Run and Debug** panel (**Ctrl/Cmd+Shift+D**). The dropdown has five
ready configs (from `.vscode/launch.json`):

| Config | What it does |
|--------|-------------|
| **1. Build knowledge base (ingest)** | Runs `scripts/ingest_kb.py` |
| **2. CLI — text mode** | `app.main --text` |
| **3. CLI — voice mode (mic)** | `app.main` |
| **4. Web API (FastAPI + mic UI)** | uvicorn on :8000 |
| **5. Run tests (pytest)** | runs the suite |

Pick one and press **F5** (or the green ▶). Set breakpoints by clicking left of any
line number to step through the code.

### 5.5 Run tests from the Testing tab
Click the **flask icon** in the left sidebar — VSCode auto-discovers the `tests/`
folder (configured in `.vscode/settings.json`) and lets you run/debug individual
tests with a click.

### 5.6 First-time run order in VSCode
1. Make sure Ollama is running (section 2).
2. Run config **1** once to build the KB.
3. Then run config **2** (text) or **4** (web).

---

## 6. PyCharm setup

PyCharm doesn't read `.vscode/`, so you configure it through its own UI (one-time).

### 6.1 Open the project
**File → Open** → select the `hotel_ai_receptionist` folder.

### 6.2 Point PyCharm at the virtual environment
**File → Settings** (macOS: **PyCharm → Settings**) → **Project: hotel_ai_receptionist
→ Python Interpreter** → gear icon → **Add Interpreter → Add Local Interpreter**.

- If you **already made the venv** (section 3.2): choose **Existing**, and set the
  interpreter to `.venv/bin/python` (Windows: `.venv\Scripts\python.exe`).
- If you **haven't**: choose **Virtualenv Environment → New**, location
  `<project>/.venv`, base interpreter Python 3.10+. Then open the PyCharm terminal
  and run `pip install -r requirements.txt`.

Click **OK** and let PyCharm index.

### 6.3 Mark the project root as Sources Root (avoids import errors)
Right-click the top-level `hotel_ai_receptionist` folder in the Project tree →
**Mark Directory as → Sources Root**. This ensures `import app...` and
`import api...` resolve cleanly.

### 6.4 Create Run Configurations
**Run → Edit Configurations… → "+" → Python**, then add these (Working directory =
the project root for all of them):

**A) Build knowledge base**
- Choice: **Script path** → `scripts/ingest_kb.py`
- Name it `Ingest KB`.

**B) CLI text mode**
- Choice: **Module name** → `app.main`
- Parameters: `--text`
- Name it `CLI text`.

**C) Web API**
- Choice: **Module name** → `uvicorn`
- Parameters: `api.main:app --reload --port 8000`
- Name it `Web API`.

**D) Tests**
- Use **"+" → Python tests → pytest**, Target = `tests` folder.

> **EnvFile (optional):** install the *EnvFile* plugin (Settings → Plugins) to
> auto-load `.env` into run configs. Not strictly needed — the app reads `.env`
> itself via pydantic-settings — but handy if you override values.

### 6.5 Run
Select a configuration top-right and press the green ▶ (or the bug icon to debug
with breakpoints). First run order is the same as VSCode: Ollama up → `Ingest KB` →
`CLI text` or `Web API`.

---

## 7. Running with Docker

No Python/Ollama install needed on your side — the containers carry everything.
Requires Docker Desktop (free for personal use / small business) or Podman.

### Base stack (app + Ollama)
```bash
docker compose up --build
```
Open <http://localhost:8000>. First run downloads the model + speech/embedding
models into named volumes (slow once, fast after).

### Production stack (+ PostgreSQL, Prometheus, Grafana)
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
```
- App: <http://localhost:8000>
- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000> (admin / admin)

Stop everything with **Ctrl+C**, then `docker compose down` (add `-v` to also wipe
the volumes/models).

---

## 8. Configuration reference

All settings live in `.env` (copied from `.env.example`). Defaults are free/local.

| Variable | Default | Meaning |
|----------|---------|---------|
| `LLM_BACKEND` | `local` | `local` (Ollama) or `openai` |
| `STT_BACKEND` | `local` | speech-to-text backend |
| `TTS_BACKEND` | `local` | text-to-speech backend |
| `EMBED_BACKEND` | `local` | embeddings backend |
| `OLLAMA_MODEL` | `llama3.2:3b` | local LLM model (see section 11) |
| `OLLAMA_HOST` | `localhost:11434` | where Ollama listens |
| `WHISPER_MODEL` | `base` | faster-whisper size (`tiny`→`large`) |
| `LOCAL_EMBED_MODEL` | `all-MiniLM-L6-v2` | local embedding model |
| `MAX_HISTORY_TURNS` | `8` | conversation turns kept as context |
| `LLM_MAX_TOKENS` | `220` | max reply length |
| `HOTEL_NAME` | `ABC Hotel` | branding in prompts |
| `CHROMA_DIR` | `./.chroma` | vector store location |
| `RESERVATION_BACKEND` | `json` | `json` (file) or `postgres` |
| `DATABASE_URL` | — | Postgres URL (when backend=postgres) |
| `ENABLE_METRICS` | `false` | expose `/metrics` for Prometheus |
| `OPENAI_API_KEY` | — | required only if any backend is `openai` |

After changing `OLLAMA_MODEL`, `WHISPER_MODEL`, or behaviour vars, just restart the
app. After changing `EMBED_BACKEND` or `LOCAL_EMBED_MODEL`, **re-run
`python scripts/ingest_kb.py`** (embeddings differ between models).

---

## 9. Verifying it works

Run the test suite — it uses stubbed models, so it needs **no Ollama, no API key,
and finishes in under a second**:
```bash
python -m pytest tests/ -q
```
Expected: `47 passed`.

Quick health check of a running web server:
```bash
curl http://localhost:8000/healthz       # -> {"status":"ok"}
curl http://localhost:8000/readyz        # -> {"status":"ready"} once KB is built
```

End-to-end booking via the API:
```bash
curl -X POST http://localhost:8000/v1/reservations \
  -H "Content-Type: application/json" \
  -d '{"guest_name":"Ada","email":"ada@example.com","room_type_id":"deluxe-king","check_in":"2026-09-01","check_out":"2026-09-03"}'
```

---

## 10. Troubleshooting

| Symptom | Cause & fix |
|---------|-------------|
| `OPENAI_API_KEY is not set` error | A `*_BACKEND` is set to `openai`. Either set the key in `.env` or change it back to `local`. |
| Replies say *"having trouble right now…"* | Ollama isn't running or the model isn't pulled. Run `ollama serve` and `ollama pull llama3.2:3b`. |
| `Knowledge base not found` | You skipped section 3.6. Run `python scripts/ingest_kb.py`. |
| VSCode/PyCharm: `ModuleNotFoundError: app` | Wrong interpreter (not the venv) or project root not marked. See 5.3 / 6.2–6.3. |
| PowerShell won't activate venv | `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` (see 3.3). |
| `pip install` fails on `sounddevice` (Windows) | Voice CLI only. Use the **web UI** (browser mic) or `--text`; or `pip install pipwin && pipwin install pyaudio`. |
| No sound in CLI voice mode | Use the web UI instead — browser audio is more reliable. Check OS mic/speaker permissions. |
| Booking-by-voice picks wrong/no tool | Small model limitation. Upgrade `OLLAMA_MODEL` (section 11) or use OpenAI. |
| First run very slow | One-time model downloads (PyTorch, Whisper, MiniLM, the LLM). Subsequent runs are fast and offline. |
| Port 8000 already in use | `uvicorn api.main:app --port 8001` (and open that port). |

---

## 11. Switching models

### Stronger local model (still free)
Edit `.env`:
```
OLLAMA_MODEL=qwen2.5:7b        # great tool-calling for its size
# or
OLLAMA_MODEL=llama3.1:8b       # stronger reasoning, needs ~8GB RAM
```
Then `ollama pull qwen2.5:7b` and restart the app. No re-ingest needed (the LLM and
the embedding model are independent). Bigger models are slower per reply but call
tools more reliably.

### OpenAI (paid, highest quality / most reliable tool-calling)
Edit `.env`:
```
LLM_BACKEND=openai
STT_BACKEND=openai
TTS_BACKEND=openai
EMBED_BACKEND=openai
OPENAI_API_KEY=sk-...
```
Then `pip install openai` and **re-run `python scripts/ingest_kb.py`** (OpenAI
embeddings use a separate vector collection). You can mix backends — e.g. keep the
LLM local but use OpenAI only for speech.

---

For architecture, data design, security, cost, and the production roadmap, see
[`docs/DESIGN.md`](DESIGN.md).
