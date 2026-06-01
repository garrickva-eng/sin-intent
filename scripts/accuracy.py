"""Normalizer accuracy scorecard.

Runs every corpus case (tests/corpus/*.yaml) through the real normalize() and
reports how the Haiku normalizer does against ground truth. Costs ~1 cheap API
call per task case (not-task / empty inputs short-circuit for free).

Run on demand:
    python scripts/accuracy.py

Metrics:
  classification        — task vs not-task correct (most important)
  ambiguity-surface     — has_ambiguity() matches ground_truth.should_surface_ambiguity
  risk-flag recall      — RISK flagged when the expected frame has one
  task-root match       — the primary action (predicate root) is correct
  high-confidence-wrong — certainty=high but the answer was materially wrong (the dangerous one)
"""

import time
from pathlib import Path

import yaml

import sin

CORPUS = Path(__file__).resolve().parents[1] / "tests" / "corpus"
PREFIXES = ("re-", "un-", "partial-", "deep-", "shallow-")


def first_root(task: str) -> str:
    """Primary predicate root of a (possibly compound, possibly prefixed) task."""
    cleaned = task
    for p in PREFIXES:
        if cleaned.startswith(p):
            cleaned = cleaned[len(p):]
            break
    return cleaned.replace("+", "-").split("-")[0]


def _retry(fn, *args, tries: int = 4):  # type: ignore[no-untyped-def]
    """Retry through transient API errors (e.g. structured-output 400s)."""
    for i in range(tries):
        try:
            return fn(*args)
        except Exception:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def main() -> None:
    files = sorted(CORPUS.glob("*.yaml"))
    rows = []
    n = len(files)
    classify_ok = 0
    amb_total = amb_ok = 0
    risk_total = risk_ok = 0
    root_total = root_ok = 0
    hcw: list[str] = []

    for f in files:
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        cid = c["id"]
        expected = c.get("expected")
        expect_task = expected is not None
        gt = c.get("ground_truth", {})
        expect_amb = bool(gt.get("should_surface_ambiguity")) if expect_task else False
        expect_risk = bool(expect_task and isinstance(expected, dict) and expected.get("risk"))

        try:
            frame = _retry(sin.normalize, c["input"])
        except Exception as e:  # noqa: BLE001
            rows.append(("ERR", cid, str(e)[:50]))
            continue

        got_task = frame is not None
        cls_ok = got_task == expect_task
        classify_ok += int(cls_ok)
        notes = []
        if not cls_ok:
            notes.append(
                f"classify: expected {'task' if expect_task else 'not-task'}, "
                f"got {'task' if got_task else 'None'}"
            )

        if expect_task and got_task:
            amb_total += 1
            got_amb = frame.has_ambiguity()
            if got_amb == expect_amb:
                amb_ok += 1
            else:
                notes.append(f"ambiguity: expected {expect_amb}, got {got_amb}")

            if expect_risk:
                risk_total += 1
                if frame.has_risk():
                    risk_ok += 1
                else:
                    notes.append("risk: expected but missing")

            root_total += 1
            er, gr = first_root(expected["task"]), first_root(frame.task)
            if er == gr:
                root_ok += 1
            else:
                notes.append(f"root: expected {er}, got {gr} (full: {frame.task})")

            if frame.certainty.value == "high" and (er != gr or (expect_amb and not got_amb)):
                hcw.append(cid)
        elif (not expect_task) and got_task and frame.certainty.value == "high":
            hcw.append(cid)

        status = "ok" if (cls_ok and not notes) else ("note" if cls_ok else "FAIL")
        rows.append((status, cid, "; ".join(notes)))

    print("=" * 80)
    for status, cid, note in rows:
        print(f"  {status:4}  {cid:26}  {note}")
    print("=" * 80)
    pct = lambda a, b: f"{(100 * a // b) if b else 0}%"  # noqa: E731
    print(f"  cases                 : {n}")
    print(f"  classification        : {classify_ok}/{n}  ({pct(classify_ok, n)})  task vs not-task")
    print(f"  ambiguity-surface     : {amb_ok}/{amb_total}  ({pct(amb_ok, amb_total)})  matches ground truth")
    print(f"  risk-flag recall      : {risk_ok}/{risk_total}  flagged when expected")
    print(f"  task-root match       : {root_ok}/{root_total}  ({pct(root_ok, root_total)})  primary action correct")
    print(f"  high-confidence-wrong : {len(hcw)}  {hcw if hcw else '(none)'}")
    print("=" * 80)


if __name__ == "__main__":
    main()
