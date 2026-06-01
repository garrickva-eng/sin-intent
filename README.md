# sin-intent

> A structured-intent layer for LLM apps. Natural-language input → an inspectable, risk-gated intent **Frame** your code can act on → natural-language response.

## What this is (honest version)

A small Python library that turns a user's message into a structured **Frame** — the action, the target, constraints, a certainty level, surfaced ambiguities, and a risk flag — using a single structured-output call to Claude. Your code acts on the Frame; the library renders the result back to natural language.

**What it does NOT claim:** SIN is *not* "smarter at understanding you" than a normal LLM call. A benchmark (see below) found that a single well-prompted call surfaces ambiguity just as well. SIN's value is the **structured artifact and the guarantees around it**:

- **Inspectable** — every interpretation is a logged, diffable, queryable object, not buried in prose.
- **Risk-gated** — irreversible actions (`delete`, external send, …) carry a RISK flag the library can *enforce* a confirmation on; the model can't quietly skip it.
- **Replayable / auditable** — Frames serialize to JSON: store them, query "every delete frame last quarter", re-run them through a fixed executor.
- **Reusable** — one intent schema across your whole app instead of hand-rolled parsing per feature.

The schema is the value, not magical ambiguity elimination.

## Status

**Working MVP.** `normalize()`, `validate()`, `humanize_query()`, `humanize_result()` all function against the Anthropic API. Run the demo: `python app.py`.

## Benchmark (the honest result)

`python scripts/benchmark.py` pits SIN against a single well-prompted Sonnet call
(given the same guidance) over the 100-case corpus:

| metric | SIN | single call |
|---|---|---|
| classification | **100/100** | 96/100 |
| ambiguity-surface rate | **99%** | 93% |
| over-ask rate *(lower = better)* | **40%** | 50% |
| high-confidence-wrong | **0%** | 4% |

**Takeaway:** SIN leads on all four metrics. The lead is most visible on harder
inputs — terse telegraphic commands ("run it", "expand on that"), heavily hedged
requests, and deep implicit-target cases — where the single-call baseline drops
tasks entirely or acts without asking. On straightforward cases both pipelines
perform equally.

SIN is still shipped as a *thin, single-call* library. The accuracy lead is real,
but it is not the primary reason to use SIN. The value is the **structured,
risk-gated, auditable Frame**: every interpretation is a logged object your code
can inspect, enforce confirmations on, serialize to JSON, and replay. The schema is
the guarantee, not just better understanding.

(See [`docs/ADR-002-benchmark-verdict.md`](docs/ADR-002-benchmark-verdict.md) for
the full benchmark history, including the original 24-case tie result and why the
gap appeared at 100 cases.)

## Quickstart

```python
import sin

sin.configure(anthropic_api_key="sk-ant-...")   # or set ANTHROPIC_API_KEY in .env

frame = sin.normalize("delete the old logs")     # natural language -> Frame
if frame is None:
    ...                                          # not a task (greeting, off-topic, ...)
elif frame.has_ambiguity():
    question = frame.clarifying_question or sin.humanize_query(frame)
    answer = input(question + " ")               # ask the user
    frame = sin.normalize(answer, context=frame) # resolve

if frame.requires_confirmation():                # irreversible -> enforce a YES
    if input("This is irreversible. Type YES: ").strip() != "YES":
        frame = None

if frame is not None:
    result = my_executor(frame)                  # YOUR code does the actual work
    print(sin.humanize_result(result, frame))    # structured result -> natural language
```

## The Frame (7 fields)

`TASK` (required) · `TARGET` · `CONSTRAINTS` · `MODALITY` · `CERTAINTY` (required) · `AMBIGUITY` · `RISK`.
Inspect with `frame.has_ambiguity()`, `frame.has_risk()`, `frame.requires_confirmation()`. Serialize with `sin.to_frame_text(frame)` (JSON) or `frame.model_dump_json()`.

## Install / develop

```bash
pip install -e ".[dev]"        # editable install with dev deps
pytest -q                      # 74 offline tests (no API needed)
python scripts/accuracy.py     # live normalizer scorecard (cheap)
python scripts/benchmark.py    # SIN vs single-call baseline
python -X utf8 app.py          # the demo CLI
```

## Project structure

```
sin-intent/
├── pyproject.toml
├── app.py                     demo CLI (the whole loop)
├── src/sin/
│   ├── __init__.py            public API: normalize, validate, humanize_query, humanize_result, to_frame_text
│   ├── config.py              configure()
│   ├── models.py              Frame, ResultFrame, and friends (the single source of truth for shape)
│   ├── normalize.py           normalize() — single structured-output call -> Frame
│   ├── validate.py            validate() — pydantic validation of structured data
│   ├── serialize.py           to_frame_text() — Frame -> canonical JSON
│   ├── humanize.py            humanize_query(), humanize_result()
│   ├── _client.py             Anthropic client + key loading
│   └── exceptions.py          ValidationError, NormalizerError, HumanizerError
├── scripts/
│   ├── accuracy.py            normalizer scorecard vs corpus ground truth
│   └── benchmark.py           SIN vs single-call baseline (ADR 002)
└── tests/
    ├── test_validate.py  test_serialize.py  test_corpus.py
    └── corpus/                YAML ground-truth cases (100/100 ✓)
```

## Models

Normalizer: `claude-haiku-4-5` (cheap; ties the bigger model on ambiguity). Humanizer: `claude-sonnet-4-6`. Configure via `sin.configure(...)`.

## License

MIT (provisional — finalize before public release).
```
