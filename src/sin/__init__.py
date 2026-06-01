"""
sin-intent — Semantic Intent Notation library.

Public API:
    configure(...)              — set API keys, model names
    normalize(text, context)    — natural language → Frame
    validate(frame_text)        — parse a SIN frame string → Frame
    humanize_query(frame)       — Frame with PENDING ambiguity → question text
    humanize_result(result, frame) — ResultFrame → response text

See README.md for usage. See SIN MVP Specification (Obsidian vault) for design.
"""

from sin.config import configure
from sin.exceptions import (
    ConfigurationError,
    HumanizerError,
    NormalizerError,
    ValidationError,
)
from sin.humanize import humanize_query, humanize_result
from sin.models import (
    AmbiguityItem,
    Certainty,
    Frame,
    Modality,
    ResultFrame,
    Risk,
    RiskLevel,
    Target,
)
from sin.normalize import normalize
from sin.serialize import to_frame_text
from sin.validate import validate

__version__ = "0.0.1"

__all__ = [
    # config
    "configure",
    # core functions
    "normalize",
    "validate",
    "to_frame_text",
    "humanize_query",
    "humanize_result",
    # models
    "Frame",
    "ResultFrame",
    "Target",
    "AmbiguityItem",
    "Risk",
    "Certainty",
    "Modality",
    "RiskLevel",
    # exceptions
    "ConfigurationError",
    "NormalizerError",
    "HumanizerError",
    "ValidationError",
]
