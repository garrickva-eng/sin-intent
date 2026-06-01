"""Library exception hierarchy."""


class SinError(Exception):
    """Base class for all sin-intent errors."""


class ConfigurationError(SinError):
    """Raised by configure() on invalid argument combinations."""


class ValidationError(SinError):
    """Raised when frame text fails grammar validation.

    Attributes:
        line: 1-based line number in the input where parsing failed.
        column: 1-based column number.
        expected: tokens the parser was expecting.
        snippet: the offending text.
    """

    def __init__(
        self,
        message: str,
        line: int | None = None,
        column: int | None = None,
        expected: list[str] | None = None,
        snippet: str | None = None,
    ) -> None:
        super().__init__(message)
        self.line = line
        self.column = column
        self.expected = expected or []
        self.snippet = snippet


class NormalizerError(SinError):
    """Raised when the normalizer LLM call fails or produces unparseable output.

    The normalizer is expected to produce a valid structured Frame. If it doesn't —
    network error, API error, or output the schema validator rejects — this
    exception wraps the underlying cause.
    """

    def __init__(self, message: str, raw_output: str | None = None, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.raw_output = raw_output
        self.__cause__ = cause


class HumanizerError(SinError):
    """Raised when a humanizer LLM call fails (network/API error)."""

    def __init__(self, message: str, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.__cause__ = cause
