"""SIN Frame data models — the 7-node MVP subset.

These are pydantic models. They are produced by the validator (parsing frame text)
and consumed by the executor. They are NOT produced directly by user code in the
common path — use sin.normalize() instead.
"""

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────


class Certainty(str, Enum):
    HIGH = "high"
    MED = "med"
    LOW = "low"


class Modality(str, Enum):
    COMMAND = "command"
    SUGGESTION = "suggestion"
    QUERY = "query"
    PROHIBIT = "prohibit"


class RiskLevel(str, Enum):
    LOW = "low"
    MED = "med"
    HIGH = "high"
    IRREVERSIBLE = "irreversible"


class ConfirmationType(str, Enum):
    NONE = "none"
    IMPLICIT = "implicit"
    EXPLICIT = "explicit"


class ResultStatus(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"
    BLOCKED = "blocked"


# ─────────────────────────────────────────────────────────────────────────────
# Node models
# ─────────────────────────────────────────────────────────────────────────────


class Target(BaseModel):
    """TARGET node — what the task operates on."""

    type: str  # "doc" | "code" | "data" | "text" | "file" | ...
    value: str  # "ref:<id>" | "inline:\"...\"" | "UNRESOLVED"
    candidates: list[str] = Field(default_factory=list)

    @property
    def is_unresolved(self) -> bool:
        return self.value == "UNRESOLVED"


class Risk(BaseModel):
    """RISK node — flags irreversible or high-impact actions."""

    level: RiskLevel
    description: str
    requires: ConfirmationType


class AmbiguityItem(BaseModel):
    """One unresolved item from the AMBIGUITY array."""

    node: Literal["TASK", "TARGET", "CONSTRAINTS", "MODALITY"]
    source: str
    candidates: list[str] = Field(default_factory=list)
    resolution: str = "PENDING"  # "PENDING" | "<resolved identifier>"

    @property
    def is_pending(self) -> bool:
        return self.resolution == "PENDING"


class Constraint(BaseModel):
    """One constraint from the CONSTRAINTS array."""

    key: str  # "max-length" | "audience" | "format" | "preserve" | ...
    value: str


# ─────────────────────────────────────────────────────────────────────────────
# Frame
# ─────────────────────────────────────────────────────────────────────────────


class Frame(BaseModel):
    """The core 7-node SIN frame (MVP)."""

    task: str  # predicate-root or compound expression
    target: Optional[Target] = None
    constraints: list[Constraint] = Field(default_factory=list)
    modality: Modality = Modality.COMMAND
    certainty: Certainty
    ambiguity: list[AmbiguityItem] = Field(default_factory=list)
    risk: Optional[Risk] = None

    # Runtime-only fields (excluded from the serialized frame).
    raw_input: Optional[str] = Field(default=None, exclude=True)
    raw_frame_text: Optional[str] = Field(default=None, exclude=True)
    # A plain-English clarifying question, produced by normalize() in the SAME call
    # when the frame is ambiguous. Lets the ambiguous path cost one call, not two.
    clarifying_question: Optional[str] = Field(default=None, exclude=True)

    def has_ambiguity(self) -> bool:
        """True if any AMBIGUITY item is still PENDING."""
        return any(item.is_pending for item in self.ambiguity)

    def has_risk(self) -> bool:
        """True if RISK node is present."""
        return self.risk is not None

    def requires_confirmation(self) -> bool:
        """True if RISK.requires is explicit (irreversible actions can't waive)."""
        return self.risk is not None and self.risk.requires == ConfirmationType.EXPLICIT


class ResultFrame(BaseModel):
    """RESULT-FRAME — produced by the user's executor, consumed by the humanizer."""

    status: ResultStatus
    confidence: Certainty
    changes: list[dict[str, object]] = Field(default_factory=list)
    unchanged: list[str] = Field(default_factory=list)
    payload: object = None  # freeform; executor-defined

    def is_success(self) -> bool:
        return self.status == ResultStatus.COMPLETE
