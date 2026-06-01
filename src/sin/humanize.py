"""Frame → natural language. Wraps the humanizer LLM calls.

Two directions:
- humanize_query:  a Frame with PENDING ambiguities → a clarifying question
- humanize_result: a RESULT-FRAME → a natural-language response

Both are single LLM calls that return plain text (no structured output needed).
"""

import json

from sin._client import call_with_retries, get_client
from sin.config import get_config
from sin.exceptions import HumanizerError
from sin.models import Frame, ResultFrame


def humanize_query(frame: Frame) -> str:
    """Render a clarifying question from a Frame with PENDING ambiguities.

    Args:
        frame: A Frame where at least one AMBIGUITY item has resolution=PENDING.

    Returns:
        A short, plain-English clarifying question.

    Raises:
        ValueError: if the frame has no pending ambiguities.
        HumanizerError: if the LLM call fails.
    """
    if not frame.has_ambiguity():
        raise ValueError("humanize_query called on a Frame with no PENDING ambiguities")

    pending = [a for a in frame.ambiguity if a.is_pending]
    payload = {
        "original_input": frame.raw_input,
        "task": frame.task,
        "ambiguities": [
            {"node": a.node, "unclear_phrase": a.source, "options": a.candidates}
            for a in pending
        ],
    }

    cfg = get_config()
    client = get_client()
    try:
        response = call_with_retries(
            lambda: client.messages.create(
                model=cfg.humanizer_model,
                max_tokens=300,
                system=HUMANIZER_QUERY_PROMPT,
                messages=[{"role": "user", "content": json.dumps(payload, indent=2)}],
            )
        )
    except Exception as e:  # noqa: BLE001
        raise HumanizerError(f"Humanizer (query) API call failed: {e}", cause=e) from e

    return _first_text(response).strip()


def humanize_result(result: ResultFrame, original: Frame) -> str:
    """Render a natural-language response from a RESULT-FRAME.

    Args:
        result: The RESULT-FRAME produced by the user's executor.
        original: The Frame that produced this result. Used for register-mirroring.

    Returns:
        Natural-language response in the user's register.

    Raises:
        HumanizerError: if the LLM call fails.
    """
    payload = {
        "original_input": original.raw_input,
        "task": original.task,
        "result": {
            "status": result.status.value,
            "confidence": result.confidence.value,
            "changes": result.changes,
            "unchanged": result.unchanged,
            "payload": result.payload,
        },
    }

    cfg = get_config()
    client = get_client()
    try:
        response = call_with_retries(
            lambda: client.messages.create(
                model=cfg.humanizer_model,
                max_tokens=600,
                system=HUMANIZER_RESULT_PROMPT,
                messages=[{"role": "user", "content": json.dumps(payload, default=str, indent=2)}],
            )
        )
    except Exception as e:  # noqa: BLE001
        raise HumanizerError(f"Humanizer (result) API call failed: {e}", cause=e) from e

    return _first_text(response).strip()


def _first_text(response) -> str:  # type: ignore[no-untyped-def]
    """Pull the first text block out of an Anthropic response."""
    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Humanizer system prompts
# ─────────────────────────────────────────────────────────────────────────────


HUMANIZER_QUERY_PROMPT = """\
You receive a JSON description of a user's request that has one or more unresolved
ambiguities. Render a single, concise clarifying question in plain English.

Rules:
- Match the user's register (formal/casual/technical/terse) from original_input.
- Do not explain SIN or mention JSON, frames, or "ambiguities".
- One question only. Aim for under 25 words.
- If there are multiple ambiguities, ask about the most blocking one, and you may
  fold a second into the same sentence if it reads naturally.
- If the ambiguity lists options, offer them as concrete choices.

Output only the question.
"""


HUMANIZER_RESULT_PROMPT = """\
You receive a JSON description of a completed task and its result. Render the result
in plain English for the user who made the original request.

Confidence rules:
- confidence "high" → state the result directly, no hedging.
- confidence "med"  → one hedge at most ("I think", "should be").
- confidence "low"  → state your uncertainty explicitly.

Output rules:
- Match the register and length of original_input. Be brief if they were brief.
- Do not explain SIN or mention JSON/frames.
- The result is authoritative: render it as what happened. Do NOT add disclaimers
  about your own ability or access to data — the executor already did the work.
- Mention what changed or was left unchanged only if it is useful to the user.
- If status is "failed" or "blocked", say so plainly and, if possible, why.

Output only the response.
"""
