"""LLM response generation, grounded in retrieved hotel context.

Backend-agnostic: delegates to whatever LLM provider the factory selected
(local Ollama by default, OpenAI if configured). Two entry points:

  generate_reply          — plain grounded reply (no tools)
  generate_reply_with_tools — runs a bounded tool-calling loop so the model can
                              actually create / look up / modify / cancel bookings
"""
from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.logging_config import get_logger
from app.prompts import system_prompt
from app.providers.factory import get_llm
from app.services.memory import ConversationMemory
from app.services.tools import TOOL_SCHEMAS, dispatch

log = get_logger(__name__)

# Safety cap so a misbehaving model can't loop forever calling tools.
MAX_TOOL_ROUNDS = 5


def _build_messages(user_text: str, memory: ConversationMemory, context: str) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt()}]
    messages += memory.as_openai_messages()
    user_content = f"{context}\n\nGuest: {user_text}" if context else user_text
    messages.append({"role": "user", "content": user_content})
    return messages


def generate_reply(user_text: str, memory: ConversationMemory, context: str = "") -> str:
    """Generate a reply without tools (used for general/info turns)."""
    settings = get_settings()
    messages = _build_messages(user_text, memory, context)
    reply = get_llm().chat(messages, max_tokens=settings.llm_max_tokens, temperature=0.3)
    log.info("LLM reply generated (%d chars)", len(reply))
    return reply


def generate_reply_with_tools(user_text: str, memory: ConversationMemory, context: str = "") -> str:
    """Generate a reply, allowing the model to call reservation tools.

    Loop: ask the model -> if it requested tools, run them and feed results back ->
    repeat until it produces a final text answer or the round cap is hit.
    """
    settings = get_settings()
    llm = get_llm()
    messages = _build_messages(user_text, memory, context)

    for round_no in range(MAX_TOOL_ROUNDS):
        turn = llm.complete(
            messages,
            tools=TOOL_SCHEMAS,
            max_tokens=settings.llm_max_tokens,
            temperature=0.2,
        )
        if not turn.tool_calls:
            reply = turn.content or (
                "I'm sorry, I couldn't process that. Let me connect you with our team."
            )
            log.info("LLM tool loop done in %d round(s)", round_no)
            return reply

        # Append the assistant's tool-request message, then each tool result.
        messages.append(turn.assistant_message or {"role": "assistant", "content": turn.content})
        for call in turn.tool_calls:
            result = dispatch(call.name, call.arguments)
            messages.append(llm.format_tool_result(call, result))

    # Hit the cap — make one last plain request for a summary answer.
    log.warning("Tool loop hit MAX_TOOL_ROUNDS=%d", MAX_TOOL_ROUNDS)
    return llm.chat(messages, max_tokens=settings.llm_max_tokens, temperature=0.3)
