#!/usr/bin/env bash
# Startup sequence for the app container:
#   1. wait for the Ollama service to answer,
#   2. ensure the LLM model is pulled (first run downloads it; then cached on a volume),
#   3. build the knowledge base if it doesn't exist yet,
#   4. launch the FastAPI server.
set -euo pipefail

OLLAMA_HOST="${OLLAMA_HOST:-http://ollama:11434}"
OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2:3b}"
CHROMA_DIR="${CHROMA_DIR:-/data/chroma}"

echo "[entrypoint] Waiting for Ollama at ${OLLAMA_HOST} ..."
for i in $(seq 1 60); do
    if curl -fsS "${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
        echo "[entrypoint] Ollama is up."
        break
    fi
    sleep 2
    if [ "$i" -eq 60 ]; then
        echo "[entrypoint] WARNING: Ollama did not respond in time; continuing anyway."
    fi
done

# Pull the model if it isn't already present (idempotent; cached on the ollama volume).
if ! curl -fsS "${OLLAMA_HOST}/api/tags" 2>/dev/null | grep -q "${OLLAMA_MODEL}"; then
    echo "[entrypoint] Pulling model ${OLLAMA_MODEL} (first run only)..."
    curl -fsS "${OLLAMA_HOST}/api/pull" -d "{\"name\":\"${OLLAMA_MODEL}\"}" || \
        echo "[entrypoint] WARNING: model pull request failed; the app will retry on first use."
fi

# Build the vector store once. The embedding model downloads on first ingest,
# then both the model cache and the store persist on mounted volumes.
if [ ! -f "${CHROMA_DIR}/chroma.sqlite3" ]; then
    echo "[entrypoint] Building knowledge base..."
    python scripts/ingest_kb.py || echo "[entrypoint] WARNING: KB build failed; check logs."
else
    echo "[entrypoint] Knowledge base already present."
fi

echo "[entrypoint] Starting FastAPI server on :8000"
exec uvicorn api.main:app --host 0.0.0.0 --port 8000
