"""Conversation personality and UX tests for Adèle."""

from __future__ import annotations

import json
from unittest.mock import Mock
from uuid import UUID

import pytest

from app.ai.persona.conversation_context import ConversationContextAnalyzer
from app.ai.persona.expressions import (
    clarification_for,
    first_name_from_display_name,
    personalize_with_name,
    pick_phrase,
    OUTFIT_CAPTION_EXPRESSIONS,
)
from app.ai.persona.message_polisher import is_first_person, polish_assistant_message, word_count
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, UserPreferencesContext, WardrobeContext, WardrobeSummary
from app.ai.services.adelle_service import AdelleService, AdelleServiceConfig
from app.ai.services.response_validator import ResponseValidator, ValidationContext


def _wardrobe(history: list[ConversationHistoryEntry] | None = None) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=1),
        conversation_history=history or [],
    )


class TestExpressions:
    """Natural phrase rotation and personalization."""

    def test_clarification_varies_by_seed(self) -> None:
        a = clarification_for("occasion", "conversation-a")
        b = clarification_for("occasion", "conversation-b")
        assert a.endswith("?")
        assert b.endswith("?")

    def test_pick_phrase_rotates(self) -> None:
        chosen = {pick_phrase(OUTFIT_CAPTION_EXPRESSIONS, f"seed-{index}") for index in range(20)}
        assert len(chosen) > 1

    def test_name_used_occasionally(self) -> None:
        results = {
            personalize_with_name("What are we dressing for?", "Esther", f"seed-{index}")
            for index in range(20)
        }
        assert any("Esther" in result for result in results)
        assert any("Esther" not in result for result in results)

    def test_first_name_extraction(self) -> None:
        assert first_name_from_display_name("Esther Laurent") == "Esther"
        assert first_name_from_display_name(None) is None


class TestConversationContext:
    """Follow-up and disagreement detection."""

    def test_detects_outfit_follow_up(self) -> None:
        analyzer = ConversationContextAnalyzer()
        history = [
            ConversationHistoryEntry(role="user", content="Build me a work outfit."),
            ConversationHistoryEntry(role="assistant", content="This feels polished for the office."),
        ]
        context = analyzer.analyze(message="What shoes instead?", history=history)
        assert context.is_outfit_follow_up is True
        assert context.editorial_hints

    def test_detects_disagreement(self) -> None:
        analyzer = ConversationContextAnalyzer()
        context = analyzer.analyze(
            message="I don't love that look.",
            history=[],
        )
        assert context.is_disagreement is True

    def test_surfaces_prior_user_preferences(self) -> None:
        analyzer = ConversationContextAnalyzer()
        history = [
            ConversationHistoryEntry(role="user", content="I prefer softer colours."),
            ConversationHistoryEntry(role="assistant", content="Noted."),
        ]
        context = analyzer.analyze(
            message="Build me something for dinner.",
            history=history,
        )
        assert any("Earlier you mentioned" in hint for hint in context.editorial_hints)
        assert any("softer colours" in hint for hint in context.editorial_hints)


class TestOutfitReadinessConversation:
    """Clarification flow respects conversation memory."""

    def test_does_not_reask_known_occasion(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(role="assistant", content="What are we dressing for?"),
            ConversationHistoryEntry(role="user", content="Dinner tonight"),
        ]
        result = evaluator.evaluate(
            message="Build me an outfit",
            payload=MessageCreateRequest(content="Build me an outfit"),
            wardrobe_context=_wardrobe(history),
            conversation_seed="conv-1",
        )
        assert result.occasion == "dinner"
        assert result.is_ready is False
        assert result.missing_fields == ("boldness",)

    def test_follow_up_ready_without_reasking(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(role="user", content="Build me a work outfit."),
            ConversationHistoryEntry(role="assistant", content="This feels polished for the office."),
        ]
        result = evaluator.evaluate(
            message="What shoes instead?",
            payload=MessageCreateRequest(content="What shoes instead?"),
            wardrobe_context=_wardrobe(history),
            conversation_seed="conv-2",
        )
        assert result.is_ready is True

    def test_clarification_is_short_and_natural(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        result = evaluator.evaluate(
            message="Build me an outfit",
            payload=MessageCreateRequest(content="Build me an outfit"),
            wardrobe_context=_wardrobe(),
            conversation_seed="conv-3",
        )
        assert result.is_ready is False
        assert word_count(result.clarification_question or "") <= 15


class TestMessagePolisher:
    """Visible message quality guardrails."""

    def test_first_person_detection(self) -> None:
        assert is_first_person("I'd wear this in a heartbeat.")
        assert not is_first_person("The stylist recommends this outfit.")

    def test_trims_overlong_messages(self) -> None:
        long_message = " ".join(["word"] * 60)
        polished, repairs = polish_assistant_message(long_message)
        assert word_count(polished) <= 50
        assert "trimmed_length" in repairs

    def test_short_caption_within_limit(self) -> None:
        message = "I'd go with this look. It's elegant, effortless and perfect for dinner."
        polished, repairs = polish_assistant_message(message)
        assert word_count(polished) <= 50
        assert is_first_person(polished)
        assert "trimmed_length" not in repairs


class TestFewShotPersonality:
    """Few-shot examples reinforce natural stylist voice."""

    def test_examples_use_first_person(self) -> None:
        from app.ai.prompts.examples.library import _EXAMPLES

        for example in _EXAMPLES:
            assert is_first_person(example.assistant_message), example.id

    def test_examples_stay_short(self) -> None:
        from app.ai.prompts.examples.library import _EXAMPLES

        for example in _EXAMPLES:
            assert word_count(example.assistant_message) <= 50, example.id

    def test_clarification_example_is_single_question(self) -> None:
        from app.ai.prompts.examples.library import _EXAMPLES

        clarification = next(example for example in _EXAMPLES if example.id == "clarification")
        assert clarification.assistant_message.count("?") == 1


@pytest.fixture()
def clarification_context(db_session):
    """User, conversation, and service for clarification tests."""
    from app.ai.intelligence.engine import FashionIntelligenceEngine
    from app.ai.prompts.registry import PromptRegistry
    from app.ai.rag.retriever import KnowledgeRetriever
    from app.ai.rag.schemas import RetrievalResult
    from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
    from app.ai.services.intent_detector import RuleBasedIntentDetector
    from app.ai.services.learned_preferences_provider import PlaceholderLearnedPreferencesProvider
    from app.ai.services.prompt_builder import PromptBuilder
    from app.ai.services.response_enricher import ResponseEnricher
    from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder
    from app.ai.style_knowledge.provider import StyleKnowledgeProvider
    from app.models.category import Category
    from app.repositories.clothing_item_repository import ClothingItemRepository
    from app.repositories.conversation_repository import ConversationRepository
    from app.repositories.outfit_repository import OutfitRepository
    from app.repositories.user_repository import UserRepository
    from app.core.security import hash_password

    gateway = Mock()
    retriever = Mock(spec=KnowledgeRetriever)
    retriever.retrieve.return_value = RetrievalResult(query="", documents=[])

    db_session.add(
        Category(
            id=UUID("11111111-1111-4111-8111-111111111101"),
            name="Tops",
            slug="tops-conversation-test",
            sort_order=1,
            is_system=True,
        )
    )
    db_session.commit()
    user = UserRepository(db_session).create(
        email="esther@example.com",
        password_hash=hash_password("password123"),
        display_name="Esther Laurent",
    )
    clothing_repo = ClothingItemRepository(db_session)
    clothing_repo.create(
        user.id,
        {
            "category_id": UUID("11111111-1111-4111-8111-111111111101"),
            "name": "Navy Tee",
            "color": "navy",
        },
    )
    conversation = ConversationRepository(db_session).create(user.id, "Styling")

    service = AdelleService(
        conversation_repository=ConversationRepository(db_session),
        intent_detector=RuleBasedIntentDetector(),
        wardrobe_context_builder=WardrobeContextBuilder(
            user_repository=UserRepository(db_session),
            clothing_item_repository=clothing_repo,
            outfit_repository=OutfitRepository(db_session),
            conversation_repository=ConversationRepository(db_session),
            style_knowledge_provider=StyleKnowledgeProvider(),
            learned_preferences_provider=PlaceholderLearnedPreferencesProvider(),
        ),
        knowledge_retriever=retriever,
        prompt_builder=PromptBuilder(PromptRegistry()),
        response_validator=ResponseValidator(),
        response_enricher=ResponseEnricher(),
        llm_gateway=gateway,
        prompt_registry=PromptRegistry(),
        fashion_intelligence_engine=FashionIntelligenceEngine(StyleKnowledgeProvider()),
        outfit_candidate_engine=RuleBasedOutfitCandidateEngine(),
        config=AdelleServiceConfig(
            temperature=0.35,
            max_conversation_messages=5,
            model_name="test-model",
            rag_top_k=3,
            rag_top_k_outfit=2,
            max_output_tokens=256,
        ),
    )
    return service, user, conversation


def test_clarification_without_llm_is_short(clarification_context) -> None:
    """Vague outfit requests return a natural clarification without calling the LLM."""
    service, user, conversation = clarification_context

    response = service.send_message(
        user,
        conversation.id,
        MessageCreateRequest(content="Build me an outfit"),
    )

    assert response.intent_source == "outfit_clarification"
    assert word_count(response.assistant_message.content) <= 15
    assert "?" in response.assistant_message.content
    service._llm_gateway.complete.assert_not_called()


def test_validator_preserves_short_first_person_caption() -> None:
    """Successful outfit captions stay short and first-person after validation."""
    payload = {
        "assistant_message": "I'd go with this look. It's elegant, effortless and perfect for dinner.",
        "recommended_item_ids": [],
        "missing_categories": [],
        "confidence": 0.9,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(
        json.dumps(payload),
        ValidationContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            allowed_item_ids=frozenset(),
            allowed_outfit_ids=frozenset(),
        ),
    )
    assert is_first_person(result.output.assistant_message)
    assert word_count(result.output.assistant_message) <= 50
