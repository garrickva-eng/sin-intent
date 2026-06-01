"""Tests for to_frame_text(): Frame → canonical JSON, and round-trip with validate()."""

import json

import pytest

import sin

FRAMES = {
    "clean": {
        "task": "summarize",
        "target": {"type": "doc", "value": "UNRESOLVED", "candidates": ["active-doc"]},
        "constraints": [{"key": "format", "value": "bullets"}],
        "modality": "command",
        "certainty": "med",
        "ambiguity": [{"node": "TARGET", "source": "this", "resolution": "PENDING"}],
    },
    "irreversible": {
        "task": "delete",
        "target": {"type": "file", "value": "UNRESOLVED"},
        "certainty": "low",
        "risk": {"level": "irreversible", "description": "delete-permanent", "requires": "explicit"},
    },
    "minimal": {"task": "summarize", "certainty": "high"},
}


def test_to_frame_text_is_json() -> None:
    frame = sin.validate(FRAMES["clean"])
    text = sin.to_frame_text(frame)
    parsed = json.loads(text)  # must be valid JSON
    assert parsed["task"] == "summarize"
    assert parsed["certainty"] == "med"


def test_to_frame_text_excludes_provenance() -> None:
    frame = sin.validate(FRAMES["clean"])
    frame.raw_input = "summarize this"  # provenance — should NOT be serialized
    parsed = json.loads(sin.to_frame_text(frame))
    assert "raw_input" not in parsed
    assert "raw_frame_text" not in parsed


@pytest.mark.parametrize("key", list(FRAMES.keys()))
def test_round_trip_preserves_frame(key: str) -> None:
    """validate -> to_frame_text -> validate yields an equivalent Frame."""
    frame_a = sin.validate(FRAMES[key])
    frame_b = sin.validate(sin.to_frame_text(frame_a))
    assert frame_a.model_dump() == frame_b.model_dump()


def test_round_trip_is_idempotent() -> None:
    frame_a = sin.validate(FRAMES["clean"])
    text_1 = sin.to_frame_text(frame_a)
    text_2 = sin.to_frame_text(sin.validate(text_1))
    assert text_1 == text_2
