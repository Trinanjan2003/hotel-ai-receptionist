#!/usr/bin/env python
"""Build (or rebuild) the hotel knowledge base vector store.

    python scripts/ingest_kb.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Allow running directly: add repo root to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.ingest import ingest  # noqa: E402


def main() -> int:
    print("Building ABC Hotel knowledge base…")
    try:
        count = ingest(reset=True)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"✅ Ingested {count} documents.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
