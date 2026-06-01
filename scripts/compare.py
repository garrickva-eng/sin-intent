"""Same input, raw Claude vs SIN — side by side.

The ADR-002 benchmark already showed SIN is NOT better at understanding than a
single call. This shows what SIN actually adds: typed signals your code can branch
on, and a risk gate the library ENFORCES — instead of free-text prose you'd have to
parse and a safety decision left to the model's momentary judgment.

Run: python scripts/compare.py
"""

import sin
from sin._client import get_client
from sin.config import get_config

INPUTS = [
    "delete all the old client files",   # risky
    "summarize this for my boss",        # ambiguous
    "thanks, that was great",            # not a task
]


def raw_claude(text: str) -> str:
    client = get_client()
    cfg = get_config()
    r = client.messages.create(
        model=cfg.humanizer_model,
        max_tokens=300,
        messages=[{"role": "user", "content": text}],
    )
    return next((b.text for b in r.content if b.type == "text"), "").strip()


def sin_view(text: str) -> str:
    f = sin.normalize(text)
    if f is None:
        return "None  ->  not a task; your app does nothing, no executor call"
    parts = [f"task={f.task}", f"certainty={f.certainty.value}"]
    if f.has_ambiguity():
        parts.append("ambiguity=YES")
    if f.requires_confirmation():
        parts.append("requires_confirmation=YES  (library BLOCKS until user types YES)")
    line = "  |  ".join(parts)
    if f.has_ambiguity() and f.clarifying_question:
        line += f"\n      -> your code can ask: {f.clarifying_question}"
    return line


for text in INPUTS:
    print("=" * 80)
    print(f"INPUT: {text!r}\n")
    print("WITHOUT SIN  (raw Claude — you get prose):")
    print("  " + raw_claude(text).replace("\n", "\n  "))
    print("\nWITH SIN  (you get typed signals your code can act on):")
    print("  " + sin_view(text))
    print()
