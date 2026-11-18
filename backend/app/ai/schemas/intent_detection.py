"""Intent detection input and result models."""

from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata


class IntentDetectionRequest(BaseModel):
    """Input payload for intent detection."""

    message: str = Field(min_length=1)
    explicit_intent: AdelleIntent | None = None
    item_metadata: ItemEvaluationMetadata | None = None


@dataclass(frozen=True)
class IntentDetectionResult:
    """Result of intent detection with the chosen routing target."""

    intent: AdelleIntent
    source: str
