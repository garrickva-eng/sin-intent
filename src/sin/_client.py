"""Anthropic client construction. Loads the API key from .env or the environment."""

import os
from pathlib import Path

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

    import anthropic

    return anthropic.Anthropic(api_key=key)
