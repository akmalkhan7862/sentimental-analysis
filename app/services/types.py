from dataclasses import dataclass, field
from typing import Any


@dataclass
class EnginePrediction:
    engine: str
    status: str  # "success" | "failed"
    predicted_label: str | None = None
    confidence_positive: float | None = None
    confidence_neutral: float | None = None
    confidence_negative: float | None = None
    overall_confidence: float | None = None
    model_version: str | None = None
    latency_ms: int = 0
    details: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None
