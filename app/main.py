"""CLI entry point for the ABC Hotel voice receptionist.

Usage:
    python -m app.main          # voice mode (mic + speaker)
    python -m app.main --text   # text mode (type instead of talk)
"""
from __future__ import annotations

import argparse
import sys

from app.config import get_settings
from app.logging_config import get_logger
from app.orchestrator import Receptionist

log = get_logger(__name__)


def _greeting() -> str:
    hotel = get_settings().hotel_name
    return f"Thank you for calling {hotel}. This is your virtual receptionist — how can I help you today?"


def run_text_mode(bot: Receptionist) -> None:
    print(f"\n🤖 {_greeting()}\n   (type 'quit' to exit, 'reset' to clear memory)\n")
    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGood,bye!")
            return
        if not user:
            continue
        if user.lower() in {"quit", "exit"}:
            print("Goodbye!")
            return
        if user.lower() == "reset":
            bot.memory.clear()
            print("(memory cleared)\n")
            continue

        result = bot.handle(user)
        tag = " [→ escalated to staff]" if result.escalated else ""
        print(f"🤖 {result.reply}{tag}")
        print(f"   ·intent={result.intent.value} domain={result.domain.value}\n")


def run_voice_mode(bot: Receptionist) -> None:
    # Imported here so text mode never requires PortAudio.
    from app.services import tts
    from app.services.audio import AudioUnavailable, play_wav_bytes, record_until_enter
    from app.services.stt import pcm16_to_wav_bytes, transcribe_wav_bytes

    settings = get_settings()
    try:
        greeting = _greeting()
        print(f"\n🤖 {greeting}\n   (press Enter to talk; Ctrl+C to exit)\n")
        play_wav_bytes(tts.synthesize(greeting))

        while True:
            input("Press Enter to speak…")
            pcm = record_until_enter()
            if not pcm:
                print("(no audio captured)\n")
                continue

            wav = pcm16_to_wav_bytes(pcm, settings.sample_rate)
            user = transcribe_wav_bytes(wav)
            if not user:
                print("(couldn't understand that — please try again)\n")
                continue
            print(f"You: {user}")

            result = bot.handle(user)
            tag = " [→ escalated to staff]" if result.escalated else ""
            print(f"🤖 {result.reply}{tag}\n")
            play_wav_bytes(tts.synthesize(result.reply))
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except AudioUnavailable as exc:
        print(f"\n⚠️  {exc}\n   Falling back to text mode.\n")
        run_text_mode(bot)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ABC Hotel AI Voice Receptionist")
    parser.add_argument("--text", action="store_true", help="text mode (no microphone)")
    args = parser.parse_args(argv)

    settings = get_settings()
    print(
        f"Backends — LLM:{settings.llm_backend} STT:{settings.stt_backend} "
        f"TTS:{settings.tts_backend} EMBED:{settings.embed_backend}",
        file=sys.stderr,
    )
    if settings.uses_openai and not settings.openai_api_key:
        print(
            "ERROR: a backend is set to 'openai' but OPENAI_API_KEY is not set.",
            file=sys.stderr,
        )
        return 1

    try:
        bot = Receptionist(max_history_turns=settings.max_history_turns)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.text:
        run_text_mode(bot)
    else:
        run_voice_mode(bot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# from fastapi import FastAPI, HTTPException
# from langchain_ollama import OllamaLLM
# from langchain_core.prompts import PromptTemplate
# from app.config import get_settings

# app = FastAPI()

# # Load the Ollama model
# model = OllamaLLM(model="qwen3:8b")

# # Define a prompt
# prompt = PromptTemplate(
#     input_variables=["query"],
#     template="You are a helpful hotel receptionist. {query}"
# )

# @app.post("/chat")
# async def chat(query: str):
#     if not query:
#         raise HTTPException(status_code=400, detail="Query cannot be empty")

#     response = model.invoke(prompt.format(query=query))
#     return {"response": response}

# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(app, host="0.0.0.0", port=8000)

