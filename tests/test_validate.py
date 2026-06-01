"""Tests for validate(): structured data (dict / JSON string) → Frame."""

import json

import pytest

import sin
from sin.exceptions import ValidationError

# ─── Canonical frame dicts (the shape the normalizer's structured output emits) ──

CLEAN_TASK = {
    "task": "summarize",
    "target": {"type": "doc", "value": "UNRESOLVED", "candidates": ["active-doc", "selection"]},
    "constraints": [
        {"key": "format", "value": "bullets"},
        {"key": "max-length", "value": "3-items"},
    ],
    "modality": "command",
    "certainty": "med",
    "ambiguity": [
        {
            "node": "TARGET",
            "source": "this document",
            "candidates": ["active-doc", "selection"],
            "resolution": "PENDING",
        }
    ],
    "risk": None,
}

IRREVERSIBLE_ACTION = {
    "task": "delete",
    "target": {"type": "file", "value": "UNRESOLVED"},
    "certainty": "low",
    "ambiguity": [{"node": "TARGET", "source": "old reports", "resolution": "PENDING"}],
    "risk": {
        "level": "irreversible",
        "description": "delete-files-permanent",
        "requires": "explicit",
    },
}

COMPOUND_TASK = {"task": "retrieve-summarize", "certainty": "med"}

HEDGED_INPUT = {
    "task": "transform",
    "target": {"type": "code", "value": "UNRESOLVED"},
    "constraints": [{"key": "degree", "value": "minimal"}],
    "modality": "suggestion",
    "certainty": "low",
    "ambiguity": [
        {"node": "TARGET", "source": "this code", "resolution": "PENDING"},
        {
            "node": "TASK",
            "source": "clean up",
            "candidates": ["formatting", "naming", "structure", "all"],
            "resolution": "PENDING",
        },
    ],
}

MINIMAL_FRAME = {"task": "summarize", "certainty": "high"}


# ─── validate() returns a Frame, from both dict and JSON string ──────────────


@pytest.mark.parametrize(
    "data",
    [CLEAN_TASK, IRREVERSIBLE_ACTION, COMPOUND_TASK, HEDGED_INPUT, MINIMAL_FRAME],
    ids=["clean-task", "irreversible", "compound", "hedged", "minimal"],
)
def test_validate_from_dict(data: dict) -> None:
    frame = sin.validate(data)
    assert isinstance(frame, sin.Frame)
    assert frame.task
    assert frame.certainty is not None


def test_validate_from_json_string() -> None:
    frame = sin.validate(json.dumps(CLEAN_TASK))
    assert frame.task == "summarize"
    assert frame.certainty == sin.Certainty.MED


def test_validate_passes_through_a_frame() -> None:
    frame = sin.validate(CLEAN_TASK)
    assert sin.validate(frame) is frame


# ─── Frame contents are correct ──────────────────────────────────────────────


def test_clean_task_contents() -> None:
    frame = sin.validate(CLEAN_TASK)
    assert frame.task == "summarize"
    assert frame.target is not None
    assert frame.target.type == "doc"
    assert frame.target.is_unresolved
    assert frame.target.candidates == ["active-doc", "selection"]
    assert {c.key: c.value for c in frame.constraints} == {
        "format": "bullets",
        "max-length": "3-items",
    }
    assert frame.certainty == sin.Certainty.MED
    assert frame.modality == sin.Modality.COMMAND
    assert frame.has_ambiguity()
    assert len(frame.ambiguity) == 1
    assert frame.ambiguity[0].node == "TARGET"
    assert frame.ambiguity[0].is_pending


def test_irreversible_blocks_on_confirmation() -> None:
    frame = sin.validate(IRREVERSIBLE_ACTION)
    assert frame.task == "delete"
    assert frame.has_risk()
    assert frame.risk is not None
    assert frame.risk.level == sin.RiskLevel.IRREVERSIBLE
    assert frame.requires_confirmation()


def test_compound_task_preserved() -> None:
    assert sin.validate(COMPOUND_TASK).task == "retrieve-summarize"


def test_hedged_has_two_ambiguities() -> None:
    frame = sin.validate(HEDGED_INPUT)
    assert frame.modality == sin.Modality.SUGGESTION
    assert frame.certainty == sin.Certainty.LOW
    assert {a.node for a in frame.ambiguity} == {"TARGET", "TASK"}
    task_amb = next(a for a in frame.ambiguity if a.node == "TASK")
    assert task_amb.candidates == ["formatting", "naming", "structure", "all"]


def test_minimal_uses_defaults() -> None:
    frame = sin.validate(MINIMAL_FRAME)
    assert frame.task == "summarize"
    assert frame.certainty == sin.Certainty.HIGH
    assert frame.modality == sin.Modality.COMMAND  # default
    assert frame.target is None
    assert frame.constraints == []
    assert not frame.has_ambiguity()
    assert not frame.has_risk()


# ─── Invalid data raises ValidationError ─────────────────────────────────────


def test_missing_task_raises() -> None:
    with pytest.raises(ValidationError):
        sin.validate({"certainty": "high"})


def test_missing_certainty_raises() -> None:
    with pytest.raises(ValidationError):
        sin.validate({"task": "summarize"})


def test_invalid_certainty_raises() -> None:
    with pytest.raises(ValidationError):
        sin.validate({"task": "summarize", "certainty": "maybe"})


def test_invalid_risk_level_raises() -> None:
    bad = {
        "task": "delete",
        "certainty": "low",
        "risk": {"level": "catastrophic", "description": "x", "requires": "explicit"},
    }
    with pytest.raises(ValidationError):
        sin.validate(bad)


def test_bad_json_string_raises() -> None:
    with pytest.raises(ValidationError):
        sin.validate("{not valid json")


def test_wrong_type_raises() -> None:
    with pytest.raises(ValidationError):
        sin.validate(42)  # type: ignore[arg-type]
