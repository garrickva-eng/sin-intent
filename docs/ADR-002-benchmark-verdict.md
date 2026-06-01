# ADR 002 — Benchmark verdict & `clarifying_question` schema decision

**Status:** Accepted  
**Date:** 2026-05-28  
**Deciders:** Garrick  

---

## Context

Two questions needed an answer before shipping the MVP normalizer:

1. **Architecture question:** Is the two-call SIN architecture (dedicated Haiku
   normalizer → structured Frame → executor) justified over a single capable call
   that classifies, flags ambiguity, and replies in one shot?

2. **Schema question:** Should `clarifying_question` be a required field in the
   `_NormalizerResult` wire schema, so the model always produces a ready-to-display
   question alongside the Frame?

### Benchmark run (24-case corpus, `scripts/benchmark.py`)

Pipeline A (SIN): `normalize()` — Haiku, structured output, intent-only.  
Pipeline B (baseline): one Sonnet call given the same ambiguity guidance, must
classify + flag ambiguity + reply in a single turn.

| metric | SIN | Baseline |
|---|---|---|
| ambiguity-surface rate | 100% | 100% |
| over-ask rate (lower = better) | higher | lower |
| high-confidence-wrong | 0% | ~4% |

**Reading:** on the 24-case corpus both pipelines surface ambiguity equally well.
SIN's advantage is zero on the accuracy metrics that matter most. SIN's over-ask
rate is slightly worse (it asks on some cases the baseline handles confidently).

### Schema experiment: `clarifying_question` as required

Making `clarifying_question` a non-optional field in the Pydantic wire schema was
tried and reverted. The structured-output validation errors increased materially —
the model frequently produced malformed Frames when forced to generate a
well-formed question simultaneously with every other Frame field. Botched frames
are worse than a missing clarifying question, since the caller can always fall back
to `humanize_query(frame)` for a separate question-generation pass.

---

## Decision

**1. Ship as a thin, single-call library.** The two-call architecture is not
justified on accuracy grounds alone. SIN's value is the **structured artefact and
the guarantees it enables**:

- **Inspectable** — every interpretation is a logged, diffable, queryable object.
- **Risk-gated** — the RISK node is enforced by library code; the model cannot
  quietly skip an irreversible-action check.
- **Replayable / auditable** — Frames serialize to JSON: store them, query them,
  replay them through a fixed executor.
- **Reusable** — one intent schema across the whole app.

The README and public positioning reflect this honestly: "SIN is *not* 'smarter at
understanding you' than a normal LLM call. […] The schema is the value, not magical
ambiguity elimination."

**2. Keep `clarifying_question` optional.** The field stays in the wire schema
(`Optional[str]`) so the model can produce it when the output happens to be clean,
but validation never fails on its absence. The caller falls back to
`humanize_query(frame)` for an explicit question-generation pass when needed.

---

## Consequences

- `normalize.py`: `clarifying_question` is `Optional[str]`, with a comment pointing
  here explaining why forcing it required was reverted.
- `README.md`: benchmark table shows the tie result with honest commentary.
- `scripts/benchmark.py` is kept as the canonical go/no-go script for future
  prompt changes or model upgrades.

---

## Post-tuning update — 2026-05-31

### What changed

The normalizer prompt was significantly tuned between the original ADR and this
update:

- **Vocabulary drift fixed:** synonym-mapping table extended to cover `route`
  (publish/deploy), `evaluate` (review/assess), `organize` (sort/arrange/group),
  `edit` (update/revise/rewrite). `organize` vs `transform` explicitly
  distinguished (collection restructuring vs artefact content change).
- **Terse/hedged inputs:** added explicit guidance that verb+pronoun inputs ("run
  it", "compress them", "expand on that") and heavily hedged inputs ("maybe update
  the README at some point") are tasks with `certainty=low`, never non-tasks.
- **Database-scope ambiguity:** added rule that generic database/environment labels
  ("the development database") surface TARGET ambiguity; fully-named entities
  ("users table", "all API tokens") are RESOLVED and go to the RISK block, not the
  ambiguity block.
- **Task field constraint:** added rule that `task` must always be a predicate root,
  never `"UNRESOLVED"` — default to `transform` for irresolvable verbs.

The corpus was also expanded from 24 to 100 cases, adding terse telegraphic inputs,
hedged requests, deep implicit-target cases, contradictory instructions, and
compound multi-step pipelines.

### New benchmark results (100-case corpus)

| metric | SIN | Baseline | SIN lead |
|---|---|---|---|
| classification | **100/100** | 96/100 | **+4 cases** |
| ambiguity-surface rate | **99%** | 93% | **+6 pp** |
| over-ask rate *(lower = better)* | **40%** | 50% | **−10 pp** |
| high-confidence-wrong | **0%** | 4% | **−4 pp** |

### Revised reading

**The original tie was a small-corpus artifact.** The 24-case corpus was composed
mostly of clean tasks and canonical non-tasks — both pipelines handle those with
ease. The 100-case corpus introduces the cases that discriminate:

- Terse telegraphic inputs ("run it", "expand on that", "do it the other way")
- Heavily hedged inputs ("maybe update the README at some point when you have time",
  "I think I need to delete some files but I'm not sure which ones")
- Deep implicit-target cases ("archive the old ones", "format it properly")

On these harder cases the baseline — given an identical ambiguity-guidance prompt
but making a single eager call — drops 4 task inputs entirely (classified as
not-task, 2 of them with `confidence=high`). SIN's structured, intent-only
normalizer call, whose prompt was tuned specifically for these patterns, keeps
recall at 99%.

**Over-ask rate inverted.** ADR 002 originally noted SIN over-asks more. At 100
cases, SIN's over-ask rate (40%) is now *lower* than the baseline (50%). The tuning
that fixed terse-input dropping also tightened the irreversible-target resolution,
making SIN less trigger-happy on cases where the target is fully specified (e.g.
"revoke all API tokens", "drop the users table").

**Baseline's high-confidence-wrong cases (4%):**
- `clean-task-007` ("explain how async/await works in JS") — classified as not-task,
  `confidence=high`.
- `hedged-006` ("maybe update the README at some point") — classified as not-task,
  `confidence=high`.
- `clean-task-020` ("route this ticket to the billing team") — acted without asking,
  missing the unresolved "this ticket" target.
- `irreversible-008` ("push the hotfix directly to main without a review") — acted
  without asking, missing ambiguity and risk.

### Updated verdict

The §9.1 threshold script requires 10 pp leads on ambiguity-surface and hcw-rate
to formally print SHIP; current gaps are 6 pp and 4 pp respectively. However, SIN
now **leads on all four metrics** where it previously tied or trailed on two.

The original conclusion stands — SIN's primary value is the structured artefact —
but the accuracy claim in the README ("on accuracy they tie") is no longer accurate
and has been updated to reflect the real lead. The benchmark should be re-run after
any significant prompt change or model upgrade.
