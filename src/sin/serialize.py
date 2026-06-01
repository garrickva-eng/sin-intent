"""Frame → canonical text. The inverse of validate().

Canonical text is JSON (the ADR 001 pivot). Round-trips with validate():
    validate(to_frame_text(frame))  ==  frame   (by model_dump)
"""

from sin.models import Frame


def to_frame_text(frame: Frame, indent: int = 2) -> str:
    """Render a Frame to canonical JSON text.

    Provenance fields (raw_input, raw_frame_text) are excluded by the model, so the
    output is the clean, re-parseable frame body.
    """
    return frame.model_dump_json(indent=indent)
