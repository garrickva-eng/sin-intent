"""Anthropic client construction. Loads the API key from .env or the environment."""

import os
import time
from pathlib import Path

import anthropic

from sin.config import get_config
from sin.exceptions import ConfigurationError


def get_client():  # type: ignore[no-untyped-def]
    """Build an Anthropic client.

    Key resolution order:
    1. Key passed to sin.configure(anthropic_api_key=...)
    2. ANTHROPIC_API_KEY in the environment (including a .env file, loaded here)

    Raises:
        ConfigurationError: no key found anywhere.
    """
    cfg = get_config()

    # Resolution order: explicit config → environment → project-root .env file.
    key = cfg.anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY")

    if not key:
        # Read the .env directly via dotenv_values (last-wins), which is robust
        # to a leftover empty placeholder line that load_dotenv would otherwise
        # latch onto. This file is src/sin/_client.py → parents[2] is the root.
        try:
            from dotenv import dotenv_values

            root_env = Path(__file__).resolve().parents[2] / ".env"
            if root_env.exists():
                value = dotenv_values(root_env).get("ANTHROPIC_API_KEY")
                if value and value.strip():
                    key = value.strip()
        except Exception:
            pass

    if not key:
        raise ConfigurationError(
            "No Anthropic API key found. Put ANTHROPIC_API_KEY=... in a .env file "
            "in the project root, or call sin.configure(anthropic_api_key=...)."
        )

    return anthropic.Anthropic(api_key=key)


# ─────────────────────────────────────────────────────────────────────────────
# Transient-error retry — for the structured-output schema-compilation 400s and
# overloads that the SDK doesn't auto-retry. Used by normalize()/humanize().
# ─────────────────────────────────────────────────────────────────────────────

_TRANSIENT_MARKERS = ("compil", "timed out", "overloaded", "try again", "temporarily")


def _is_transient(e: Exception) -> bool:
    """True for errors worth retrying — overloads, timeouts, 5xx, and the
    structured-output schema-compilation 400. NOT auth / permission / balance /
    genuine bad-request errors, which should fail fast."""
    if isinstance(e, (anthropic.InternalServerError, anthropic.APITimeoutError, anthropic.APIConnectionError)):
        return True
    if isinstance(e, anthropic.APIStatusError):
        if e.status_code >= 500:
            return True
        if e.status_code == 400:
            msg = (getattr(e, "message", "") or str(e)).lower()
            return any(m in msg for m in _TRANSIENT_MARKERS)
    return False


def call_with_retries(make_call, tries: int = 4):  # type: ignore[no-untyped-def]
    """Run an API-invoking callable, retrying transient errors with backoff."""
    for attempt in range(tries):
        try:
            return make_call()
        except Exception as e:  # noqa: BLE001
            if attempt < tries - 1 and _is_transient(e):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
