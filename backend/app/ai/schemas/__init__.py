"""Pydantic schemas for Adèle AI API contracts."""

from app.ai.schemas.conversation import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummaryResponse,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.intent_detection import IntentDetectionRequest, IntentDetectionResult
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.schemas.learned_preferences import LearnedUserPreferences
from app.ai.schemas.message import MessageCreateRequest, MessageResponse, SendMessageResponse
from app.ai.schemas.prompt_output import ADELE_JSON_OUTPUT_CONTRACT, AdellePromptOutput
from app.ai.schemas.wardrobe_context import (
    ContextRequestOptions,
    WardrobeContext,
    WardrobeContextRequest,
)
from app.ai.schemas.structured_response import (
    AdelleStructuredResponse,
    RecommendationExplanation,
    ShoppingRecommendation,
)

__all__ = [
    "ADELE_JSON_OUTPUT_CONTRACT",
    "AdelleIntent",
    "AdellePromptOutput",
    "AdelleStructuredResponse",
    "ConversationCreate",
    "ConversationDetailResponse",
    "ConversationListResponse",
    "ConversationSummaryResponse",
    "IntentDetectionRequest",
    "IntentDetectionResult",
    "ItemEvaluationMetadata",
    "LearnedUserPreferences",
    "MessageCreateRequest",
    "MessageResponse",
    "SendMessageResponse",
    "ContextRequestOptions",
    "WardrobeContext",
    "WardrobeContextRequest",
    "RecommendationExplanation",
    "ShoppingRecommendation",
]
