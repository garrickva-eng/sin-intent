"""Library configuration — API keys, model selection, behavior flags."""

from dataclasses import dataclass, field
from typing import Optional

from sin.exceptions import ConfigurationError


@dataclass
class _Config:
    """Mutable global library config. Populated by configure()."""

    anthropic_api_key: Optional[str] = None
    normalizer_model: str = "claude-haiku-4-5"
    humanizer_model: str = "claude-sonnet-4-6"
    # Confirmation gate behavior (MVP spec §M3)
    require_confirm_on_med_certainty: bool = True
    require_confirm_on_any_risk: bool = True
    # Telemetry
    log_frames: bool = False
    log_path: Optional[str] = None


_config = _Config()


def configure(
    anthropic_api_key: Optional[str] = None,
    normalizer_model: Optional[str] = None,
    humanizer_model: Optional[str] = None,
    require_confirm_on_med_certainty: Optional[bool] = None,
    require_confirm_on_any_risk: Optional[bool] = None,
    log_frames: Optional[bool] = None,
    log_path: Optional[str] = None,
) -> None:
    """Configure library defaults. Call once at app startup.

    Args:
        anthropic_api_key: Anthropic API key. If None, reads ANTHROPIC_API_KEY env var.
        normalizer_model: Model name for the normalizer call (default Haiku-class).
        humanizer_model: Model name for the humanizer call (default Sonnet-class).
        require_confirm_on_med_certainty: Block execution on CERTAINTY:med frames
            until caller explicitly confirms. Default True.
        require_confirm_on_any_risk: Block execution on any RISK present until
            caller explicitly confirms. Default True.
        log_frames: Persist frames to disk for analysis. Default False.
        log_path: Where to write logs. Required if log_frames=True.

    Raises:
        ConfigurationError: invalid combination of args.
    """
    if anthropic_api_key is not None:
        _config.anthropic_api_key = anthropic_api_key
    if normalizer_model is not None:
        _config.normalizer_model = normalizer_model
    if humanizer_model is not None:
        _config.humanizer_model = humanizer_model
    if require_confirm_on_med_certainty is not None:
        _config.require_confirm_on_med_certainty = require_confirm_on_med_certainty
    if require_confirm_on_any_risk is not None:
        _config.require_confirm_on_any_risk = require_confirm_on_any_risk
    if log_frames is not None:
        _config.log_frames = log_frames
    if log_path is not None:
        _config.log_path = log_path

    if _config.log_frames and not _config.log_path:
        raise ConfigurationError("log_frames=True requires log_path to be set")


def get_config() -> _Config:
    """Internal accessor. Library code reads config here."""
    return _config
