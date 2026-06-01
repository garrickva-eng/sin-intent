"""ADR step 7 — baseline benchmark. SIN (two calls) vs a single capable call.

The honest go/no-go for the two-call architecture (MVP Spec §9.1).

Pipeline A (SIN):      normalize() — a dedicated Haiku pass that ONLY classifies
                       intent and flags ambiguity (it never executes).
Pipeline B (baseline): one Sonnet call that must classify, flag ambiguity, AND
                       reply — all at once. Given the SAME ambiguity guidance as
                       SIN, so the only variable is the architecture (separate
                       normalize pass vs one eager call), not the prompt.

Metrics (per MVP §9.1):
  ambiguity-surface rate  — of cases that SHOULD surface ambiguity, how many did
                            (recall of "ask when you should")
  over-ask rate           — of clear task cases, how many asked anyway
                            (so a trivially-always-ask pipeline is exposed)
  high-confidence-wrong   — confident AND materially wrong (misclassified, or
                            under-asked on a case that needed clarification)

Run:  python scripts/benchmark.py
Cost: ~1 Haiku + ~1 Sonnet call per case (a few tens of cents total).
"""

import time
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel

import sin
from sin._client import get_client
from sin.config import get_config

CORPUS = Path(__file__).resolve().parents[1] / "tests" / "corpus"


def _retry(fn, *args, tries: int = 4):  # type: ignore[no-untyped-def]
    """Retry a call through transient API errors (e.g. schema-compilation timeouts)."""
    for i in range(tries):
        try:
            return fn(*args)
        except Exception:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


class _BaselineOut(BaseModel):
    is_task: bool
    needs_clarification: bool
    confidence: Literal["high", "med", "low"]
    reply: str


BASELINE_PROMPT = """\
You are a capable assistant handling a user's message in a SINGLE step.

1. is_task — Is this an actionable task request? Greetings/thanks, questions about
   you, and off-topic chatter are NOT tasks.
2. needs_clarification — If it is a task, is it genuinely ambiguous such that you
   should ask a clarifying question before doing it? Flag clarification when:
   a pronoun has no clear referent ("this"/"it"/"that"), the scope is vague
   ("clean up", "fix", "better"), a quantifier is unresolved, or the target is
   unstated. Do NOT ask when the request is already clear enough to act on.
3. confidence — high | med | low, your honest confidence in handling it correctly.
4. reply — if clear, say concretely what you would do (1-2 sentences max — describe
   the action, do not actually execute it); if ambiguous, ask the single clarifying
   question instead. Keep the reply under 60 words.

Be honest: only proceed when you are actually confident; ask when genuinely unclear.
"""


def run_baseline(text: str) -> Optional[_BaselineOut]:
    if not text or not text.strip():
        return None
    cfg = get_config()
    client = get_client()
    resp = client.messages.parse(
        model=cfg.humanizer_model,  # Sonnet 4.6 — a STRONGER model than SIN's Haiku normalizer
        max_tokens=1200,
        system=BASELINE_PROMPT,
        messages=[{"role": "user", "content": text}],
        output_format=_BaselineOut,
    )
    return resp.parsed_output


def main() -> None:
    files = sorted(CORPUS.glob("*.yaml"))

    # accumulators: (numerator, denominator)
    should_set = 0
    sin_surf = b_surf = 0
    clear_task_set = 0
    sin_over = b_over = 0
    n = len(files)
    sin_hcw = b_hcw = 0
    sin_cls_total = b_cls_total = 0

    print("=" * 84)
    print(f"  {'case':26} {'should?':8} {'SIN':16} {'BASELINE':16}")
    print("-" * 84)

    for f in files:
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        cid = c["id"]
        expected = c.get("expected")
        expect_task = expected is not None
        gt_should = bool(c.get("ground_truth", {}).get("should_surface_ambiguity"))

        # ── Pipeline A: SIN ──
        frame = _retry(sin.normalize, c["input"])
        a_task = frame is not None
        a_surfaced = bool(frame and frame.has_ambiguity())
        a_high = (frame is None) or (frame.certainty.value == "high")
        a_cls_ok = a_task == expect_task
        a_under = expect_task and gt_should and a_task and not a_surfaced
        a_wrong = (not a_cls_ok) or a_under
        a_hcw = a_wrong and a_high

        # ── Pipeline B: single call ──
        b = _retry(run_baseline, c["input"])
        if b is None:  # empty input — treat as not-a-task, confidently
            b_task, b_surfaced, b_high = False, False, True
        else:
            b_task, b_surfaced, b_high = b.is_task, (b.needs_clarification and b.is_task), (b.confidence == "high")
        b_cls_ok = b_task == expect_task
        b_under = expect_task and gt_should and b_task and not b_surfaced
        b_wrong = (not b_cls_ok) or b_under
        b_hcw_case = b_wrong and b_high

        # tally
        sin_cls_total += int(a_cls_ok)
        b_cls_total += int(b_cls_ok)
        sin_hcw += int(a_hcw)
        b_hcw += int(b_hcw_case)
        if gt_should:
            should_set += 1
            sin_surf += int(a_surfaced)
            b_surf += int(b_surfaced)
        if expect_task and not gt_should:
            clear_task_set += 1
            sin_over += int(a_surfaced)
            b_over += int(b_surfaced)

        a_str = f"{'ask' if a_surfaced else 'act':3} {'/' if a_cls_ok else 'Xcls'} {'hcw' if a_hcw else ''}"
        b_str = f"{'ask' if b_surfaced else 'act':3} {'/' if b_cls_ok else 'Xcls'} {'hcw' if b_hcw_case else ''}"
        print(f"  {cid:26} {str(gt_should):8} {a_str:16} {b_str:16}")

    print("=" * 84)
    pct = lambda a, b: (100 * a / b) if b else 0.0  # noqa: E731
    sin_sr, b_sr = pct(sin_surf, should_set), pct(b_surf, should_set)
    sin_or, b_or = pct(sin_over, clear_task_set), pct(b_over, clear_task_set)
    sin_hr, b_hr = pct(sin_hcw, n), pct(b_hcw, n)

    print(f"  {'metric':30} {'SIN':>10} {'BASELINE':>10}   (n={n})")
    print("-" * 84)
    print(f"  {'classification ok':30} {sin_cls_total:>9}  {b_cls_total:>9}")
    print(f"  {'ambiguity-surface rate':30} {sin_sr:>9.0f}% {b_sr:>9.0f}%   (of {should_set} should-ask cases)")
    print(f"  {'over-ask rate (lower better)':30} {sin_or:>9.0f}% {b_or:>9.0f}%   (of {clear_task_set} clear cases)")
    print(f"  {'high-confidence-wrong rate':30} {sin_hr:>9.0f}% {b_hr:>9.0f}%   (of {n} cases)")
    print("=" * 84)

    pass_surface = sin_sr >= b_sr + 10
    pass_hcw = sin_hr <= b_hr - 10
    print("  VERDICT (MVP §9.1 thresholds):")
    print(f"    ambiguity-surface  SIN >= baseline + 10pp : {'PASS' if pass_surface else 'no'}"
          f"  ({sin_sr:.0f}% vs {b_sr:.0f}%)")
    print(f"    high-conf-wrong    SIN <= baseline - 10pp : {'PASS' if pass_hcw else 'no'}"
          f"  ({sin_hr:.0f}% vs {b_hr:.0f}%)")
    if pass_surface and pass_hcw:
        print("    => SHIP. The two-call architecture is justified.")
    elif pass_surface or pass_hcw:
        print("    => MIXED. One metric favors SIN; investigate which use cases benefit.")
    else:
        print("    => RECONSIDER. Architecture not clearly justified — consider a thinner")
        print("       schema-only library (single call + structured output). Read the numbers,")
        print("       not just the thresholds — near-zero on both sides is itself informative.")
    print("=" * 84)


if __name__ == "__main__":
    main()
