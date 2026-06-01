"""SIN demo CLI — the whole loop in one runnable program.

Type a sentence. SIN figures out what you mean, asks if it's unsure, confirms
anything irreversible, then replies. Quit with 'quit', 'exit', or an empty line.

    python app.py

This is a DEMO. The "executor" here is a stub — in a real app, YOUR code does the
actual work using the Frame. SIN's job is everything around that: understanding the
request, surfacing ambiguity, gating risk, and rendering the result.
"""

import sin
from sin.exceptions import HumanizerError, NormalizerError
from sin.models import Certainty, Frame, ResultFrame, ResultStatus

QUIT_WORDS = {"quit", "exit", "q", "bye"}


def frame_summary(frame: Frame) -> str:
    """One compact line showing the structured intent — the 'inspectable' part."""
    bits = [f"task={frame.task}", f"certainty={frame.certainty.value}"]
    if frame.target is not None:
        bits.append(f"target={frame.target.value}")
    if frame.has_ambiguity():
        bits.append("(needs clarification)")
    if frame.has_risk():
        bits.append(f"(RISK: {frame.risk.level.value})")
    if frame.certainty == Certainty.HIGH and not frame.has_ambiguity():
        bits.append("(resolved)")
    return "  [SIN] " + "  ".join(bits)


def run_executor(frame: Frame) -> ResultFrame:
    """STUB executor. In a real app, your code does the actual work here.

    The demo just reports what it would have done, so the humanizer has a result
    to render and you can see the full round trip.
    """
    target = frame.target.value if frame.target else "the input"
    return ResultFrame(
        status=ResultStatus.COMPLETE,
        confidence=Certainty.HIGH,
        changes=[{"type": frame.task, "count": 1}],
        payload=f"Completed: {frame.task} applied to {target}.",
    )


def ask(prompt: str) -> str:
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return "quit"


def main() -> None:
    print("SIN demo. Tell me what you'd like done. (quit to exit)\n")

    while True:
        text = ask("You: ").strip()
        if not text or text.lower() in QUIT_WORDS:
            print("\nBye.")
            return

        try:
            frame = sin.normalize(text)
        except NormalizerError as e:
            print(f"SIN: (sorry, I had trouble understanding that: {e})\n")
            continue

        # Not a task — acknowledge and move on.
        if frame is None:
            print("SIN: Got it — nothing to do there. What would you like to work on?\n")
            continue

        print(frame_summary(frame))

        # Surface ambiguity instead of guessing — one clarification round.
        # The clarifying question comes back from normalize() in the same call;
        # humanize_query is only a fallback if the model didn't produce one.
        if frame.has_ambiguity():
            question = frame.clarifying_question
            if not question:
                try:
                    question = sin.humanize_query(frame)
                except HumanizerError:
                    question = "Could you give me a bit more detail?"
            print(f"SIN: {question}")
            answer = ask("You: ").strip()
            if not answer or answer.lower() in QUIT_WORDS:
                print("SIN: No problem, dropping that.\n")
                continue
            resolved = sin.normalize(answer, context=frame)
            if resolved is None:
                # The clarification wasn't a task answer (a cancellation, an
                # off-topic remark, etc.) — abort this turn rather than running
                # the still-unresolved original request.
                print("SIN: Okay — I'll drop that. What next?\n")
                continue
            frame = resolved
            print(frame_summary(frame))

        # Gate irreversible actions — cannot be skipped.
        if frame.requires_confirmation():
            tgt = frame.target.value if frame.target else "this"
            print(f"SIN: This is irreversible ({frame.risk.description}). "
                  f"Type YES to permanently {frame.task} {tgt}.")
            if ask("You: ").strip().upper() != "YES":
                print("SIN: Cancelled — nothing was changed.\n")
                continue

        # Hand the validated frame to the (stub) executor, then render the result.
        result = run_executor(frame)
        print("  [executor] stub — your app's real work happens here")
        try:
            reply = sin.humanize_result(result, frame)
        except HumanizerError:
            reply = "Done."
        print(f"SIN: {reply}\n")


if __name__ == "__main__":
    main()
