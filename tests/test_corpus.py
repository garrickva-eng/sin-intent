"""Structural tests for the test corpus.

Verifies every YAML file in tests/corpus/ is well-formed:
- Loads without YAML errors
- Has required top-level keys
- `expected` block has correct structure (or is null for not-task)
- `ground_truth` block is present and well-formed

These tests do NOT exercise the normalizer. They protect against malformed
corpus entries that would silently break the W4 corpus runner.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

CORPUS_DIR = Path(__file__).parent / "corpus"

VALID_CATEGORIES = {
    "clean-task-explicit-intent",
    "task-with-implicit-target",
    "task-with-ambiguous-scope",
    "task-with-hedging",
    "irreversible-action",
    "compound-task",
    "not-task-phatic",
    "not-task-meta",
    "not-task-off-topic",
    "edge-case",
}

VALID_NOT_TASK_REASONS = {"phatic", "meta-question", "off-topic", "ambiguous"}

VALID_PREDICATE_ROOTS = {
    # Cognitive
    "analyze", "evaluate", "compare", "classify", "infer", "explain", "predict",
    # Generative
    "generate", "expand", "reduce", "transform", "translate", "merge", "split",
    # Operative
    "retrieve", "store", "delete", "execute", "validate", "repair", "route",
    # Communicative
    "summarize", "query", "confirm", "notify", "request",
    # Other (MVP)
    "combine", "edit", "find", "organize",
}

VALID_CERTAINTY = {"high", "med", "low"}
VALID_MODALITY = {"command", "suggestion", "query", "prohibit"}
VALID_RISK_LEVEL = {"low", "med", "high", "irreversible"}
VALID_REQUIRES = {"none", "implicit", "explicit"}


def _yaml_files() -> list[Path]:
    return sorted(p for p in CORPUS_DIR.glob("*.yaml") if p.name != "README.md")


@pytest.mark.parametrize("path", _yaml_files(), ids=lambda p: p.stem)
def test_corpus_yaml_well_formed(path: Path) -> None:
    """Every YAML loads and has the required top-level fields."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"{path.name}: must be a mapping"

    # Required top-level fields
    for required in ("id", "category", "input", "ground_truth"):
        assert required in data, f"{path.name}: missing '{required}'"

    # ID matches filename stem
    assert data["id"] == path.stem, f"{path.name}: id '{data['id']}' must match filename stem '{path.stem}'"

    # Category is valid
    assert data["category"] in VALID_CATEGORIES, (
        f"{path.name}: unknown category '{data['category']}'"
    )

    # Input must be a string. Empty inputs are allowed only for edge-case category
    # (testing what the normalizer does with degenerate input).
    assert isinstance(data["input"], str), f"{path.name}: 'input' must be a string"
    if data["category"] != "edge-case":
        assert data["input"].strip(), (
            f"{path.name}: 'input' must be non-empty for non-edge-case categories"
        )

    # ground_truth has expected structure
    gt = data["ground_truth"]
    assert isinstance(gt, dict), f"{path.name}: 'ground_truth' must be a mapping"
    assert "should_surface_ambiguity" in gt, f"{path.name}: ground_truth missing 'should_surface_ambiguity'"
    assert isinstance(gt["should_surface_ambiguity"], bool), (
        f"{path.name}: 'should_surface_ambiguity' must be bool"
    )
    assert "rationale" in gt and gt["rationale"], (
        f"{path.name}: 'rationale' must be a non-empty string"
    )


@pytest.mark.parametrize("path", _yaml_files(), ids=lambda p: p.stem)
def test_corpus_expected_block(path: Path) -> None:
    """The 'expected' block is either null (not-task) or a well-formed frame spec."""
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    expected = data.get("expected")

    if expected is None:
        # Null expected = normalizer returns None. Allowed for not-task-* and edge-case.
        assert "expected_not_task_reason" in data, (
            f"{path.name}: expected is null but 'expected_not_task_reason' is missing"
        )
        assert data["expected_not_task_reason"] in VALID_NOT_TASK_REASONS, (
            f"{path.name}: invalid not_task_reason '{data['expected_not_task_reason']}'"
        )
        assert data["category"].startswith("not-task") or data["category"] == "edge-case", (
            f"{path.name}: null expected only allowed for not-task-* or edge-case categories"
        )
        return

    # Task case — expected must have task and certainty
    assert isinstance(expected, dict), f"{path.name}: 'expected' must be a mapping"
    assert "task" in expected, f"{path.name}: expected.task is required"
    assert "certainty" in expected, f"{path.name}: expected.certainty is required"

    # Validate certainty value
    assert expected["certainty"] in VALID_CERTAINTY, (
        f"{path.name}: invalid certainty '{expected['certainty']}'"
    )

    # Validate task is composed of legal predicate roots (with optional prefixes/ops)
    _validate_task_expr(expected["task"], path.name)

    # Optional fields, if present, must be well-formed
    if "modality" in expected:
        assert expected["modality"] in VALID_MODALITY, (
            f"{path.name}: invalid modality '{expected['modality']}'"
        )

    if "risk" in expected:
        risk = expected["risk"]
        assert risk["level"] in VALID_RISK_LEVEL, f"{path.name}: invalid risk.level"
        assert risk["requires"] in VALID_REQUIRES, f"{path.name}: invalid risk.requires"


def _validate_task_expr(expr: str, filename: str) -> None:
    """Walk a compound task expression and check each root is legal."""
    # Split on + and -, then strip optional prefixes
    parts = expr.replace("+", "-").split("-")
    valid_prefixes = ("re", "un", "partial", "deep", "shallow")
    for raw in parts:
        if not raw:
            continue
        # If part begins with a prefix that's followed by content, strip prefix
        for prefix in valid_prefixes:
            if raw == prefix:
                # e.g. "deep" alone isn't a root, but "deep-analyze" gets here as "deep" then "analyze"
                # The prefix itself isn't a root, so allow it
                return
        # Otherwise must be a valid root
        if raw in valid_prefixes:
            continue
        assert raw in VALID_PREDICATE_ROOTS, (
            f"{filename}: '{raw}' in task '{expr}' is not a valid predicate root"
        )


def test_corpus_has_minimum_coverage() -> None:
    """Sanity check: corpus has at least one entry per major category."""
    files = _yaml_files()
    assert len(files) >= 5, f"Corpus too small: {len(files)} files"

    categories_seen = set()
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        categories_seen.add(data["category"])

    # The MVP target is 100 cases across 10 categories; this is a floor.
    assert len(categories_seen) >= 3, (
        f"Corpus only covers {len(categories_seen)} categories; need broader coverage"
    )


def test_corpus_ids_are_unique() -> None:
    """No two corpus files share the same id."""
    ids = []
    for path in _yaml_files():
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        ids.append(data["id"])
    duplicates = {i for i in ids if ids.count(i) > 1}
    assert not duplicates, f"Duplicate corpus ids: {duplicates}"
