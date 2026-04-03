from pathlib import Path

import yaml

_data = yaml.safe_load((Path(__file__).with_name("pricing.yaml")).read_text()) or {}
_models = _data.get("models", {})


def get_model_pricing(model_id: str) -> tuple[float, float]:
    """Returns (input_price, output_price) per token."""
    model = _models.get(model_id, {})
    return model.get("input", 0.0) / 1_000_000, model.get("output", 0.0) / 1_000_000


def get_model_context_window_tokens(model_id: str) -> int | None:
    """Returns the configured context window size for a model, if known."""
    model = _models.get(model_id, {})
    value = model.get("context_window_tokens")
    return int(value) if value else None
