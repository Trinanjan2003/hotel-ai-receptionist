"""Pluggable model-provider layer.

Each capability (LLM, STT, TTS, embeddings) has a small protocol and one
implementation per backend. `factory.py` picks the implementation from settings,
so the rest of the app never imports a concrete provider directly.
"""
