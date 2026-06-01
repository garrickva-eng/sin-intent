"""Structured data → Frame. Validation via pydantic (the JSON pivot — ADR 001).

Before the pivot this parsed a custom SIN text grammar with lark. Now Frames are
JSON/dicts (produced by the normalizer's structured output), and validation is just
pydantic's model_validate. The custom grammar, parser, and transformer are retired.
"""

import json
from typing import Union

from pydantic import ValidationError as _PydanticValidationError

from sin.exceptions import ValidationError
from sin.models import Frame


def validate(data: Union[Frame, dict, str]) -> Frame:
    """Validate structured data into a Frame.

    Args:
        data: One of —
            - a dict (e.g. from model_dump() or json.loads of frame JSON),
            - a JSON string,
            - an existing Frame (returned as-is).

    Returns:
        A validated Frame.

    Raises:
        ValidationError: data is not valid JSON, or does not satisfy the Frame schema.
    """
    if isinstance(data, Frame):
        return data

    if isinstance(data, str):
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError as e:
            raise ValidationError(f"Frame JSON did not parse: {e}", snippet=data[:200]) from e
    elif isinstance(data, dict):
        parsed = data
    else:
        raise ValidationError(
            f"validate() expects a dict, JSON string, or Frame; got {type(data).__name__}"
        )

    try:
        return Frame.model_validate(parsed)
    except _PydanticValidationError as e:
        raise ValidationError(f"Frame failed schema validation: {e}") from e
