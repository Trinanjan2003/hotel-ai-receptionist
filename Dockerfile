# syntax=docker/dockerfile:1
#
# ABC Hotel AI Voice Receptionist — application image (FastAPI + web mic UI).
# Free & open-source: based on the official python:3.12-slim image (PSF/Docker
# Official Images, no subscription). Builds and runs identically under Docker
# Engine, Docker Desktop's free tier, or Podman.
#
# The local LLM (Ollama) runs in its OWN container — see docker-compose.yml.
# This image holds the app + local STT/TTS/embeddings.

# ---------------------------------------------------------------- frontend build
# Compile the React/Tailwind dashboard to static assets. This stage is discarded;
# only the built output is copied into the final image (no Node at runtime).
FROM node:20-slim AS frontend
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
# Vite's outDir is ../api/static_app; redirect it here for the copy below.
RUN npm run build -- --outDir /ui/dist --emptyOutDir

# ---------------------------------------------------------------- runtime image
FROM python:3.12-slim

# espeak-ng: the speech engine pyttsx3 uses on Linux (the Windows SAPI5 voices
# aren't available in a Linux container). libgomp1: needed by faster-whisper.
RUN apt-get update && apt-get install -y --no-install-recommends \
        espeak-ng \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install CPU-only PyTorch first (sentence-transformers/faster-whisper pull it in;
# the default build would otherwise download ~2GB of unused CUDA libraries).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY app/ ./app/
COPY api/ ./api/
COPY data/ ./data/
COPY scripts/ ./scripts/
COPY docker/entrypoint.sh ./docker/entrypoint.sh
RUN chmod +x ./docker/entrypoint.sh

# Drop in the compiled dashboard so FastAPI serves it at "/".
COPY --from=frontend /ui/dist ./api/static_app

# Default backends are local/free; the app talks to the Ollama container by name.
ENV LLM_BACKEND=local \
    STT_BACKEND=local \
    TTS_BACKEND=local \
    EMBED_BACKEND=local \
    OLLAMA_HOST=http://ollama:11434 \
    OLLAMA_MODEL=llama3.2:3b \
    CHROMA_DIR=/data/chroma \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# Liveness check the orchestrator's HTTP health endpoint.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD curl -fsS http://localhost:8000/healthz || exit 1

ENTRYPOINT ["./docker/entrypoint.sh"]
