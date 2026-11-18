"""Adèle AI service layer."""

from app.ai.services.adelle_service import AdelleService, AdelleServiceConfig
from app.ai.services.conversation_service import ConversationService
from app.ai.services.intent_detector import (
    IntentDetector,
    RuleBasedIntentDetector,
    build_intent_detection_request,
)
from app.ai.services.learned_preferences_provider import (
    LearnedPreferencesProvider,
    PlaceholderLearnedPreferencesProvider,
)
from app.ai.services.prompt_builder import PromptBuilder
from app.ai.services.response_enricher import ResponseEnricher
from app.ai.services.response_validator import ResponseValidator
from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder
from app.ai.services.wardrobe_gap_analyzer import WardrobeGapAnalyzer

__all__ = [
    "AdelleService",
    "AdelleServiceConfig",
    "ConversationService",
    "IntentDetector",
    "LearnedPreferencesProvider",
    "PlaceholderLearnedPreferencesProvider",
    "PromptBuilder",
    "ResponseEnricher",
    "ResponseValidator",
    "RuleBasedIntentDetector",
    "WardrobeContextBuilder",
    "WardrobeGapAnalyzer",
    "build_intent_detection_request",
]
