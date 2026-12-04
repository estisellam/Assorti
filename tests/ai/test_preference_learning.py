"""Tests for deterministic preference learning."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.ai.fashion_intelligence.evaluators.user_preference import UserPreferenceEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.preference_learning.service import (
    GarmentLearningSnapshot,
    OutfitLearningSnapshot,
    PreferenceLearningInput,
    PreferenceLearningService,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry


def _signal(value: str, *, confidence: float = 0.8, evidence: int = 2) -> PreferenceSignal:
    return PreferenceSignal(
        value=value,
        confidence=confidence,
        evidence_count=evidence,
        last_updated=datetime.now(timezone.utc),
    )


class TestPreferenceLearningService:
    """Preference profiles aggregate explicit and implicit signals."""

    def test_learns_explicit_stored_preferences(self) -> None:
        service = PreferenceLearningService()
        profile = service.build_profile(
            PreferenceLearningInput(
                stored_preferences={
                    "favorite_colors": ["Navy", "Cream"],
                    "avoided_colors": ["Red"],
                    "favorite_styles": ["quiet_luxury"],
                }
            )
        )

        assert profile.has_signals()
        assert "navy" in profile.flatten_favorite_colors()
        assert "red" in profile.flatten_disliked_colors()
        assert "quiet_luxury" in profile.flatten_preferred_styles()
        assert profile.favorite_colors[0].confidence >= 0.8

    def test_learns_from_favorite_outfits_and_garments(self) -> None:
        shoe_id = uuid4()
        service = PreferenceLearningService()
        profile = service.build_profile(
            PreferenceLearningInput(
                garments=[
                    GarmentLearningSnapshot(
                        id=shoe_id,
                        name="Brown Loafers",
                        category="shoes",
                        color="brown",
                        is_favorite=True,
                    )
                ],
                outfits=[
                    OutfitLearningSnapshot(
                        id=uuid4(),
                        is_favorite=True,
                        style_label="Quiet Luxury",
                        color_strategy="neutral_palette",
                        item_ids=(shoe_id,),
                        updated_at=datetime.now(timezone.utc),
                    )
                ],
            )
        )

        assert any(signal.value == "brown" for signal in profile.favorite_colors)
        assert any(signal.value == "loafers" for signal in profile.favorite_shoe_categories)
        assert any(signal.value == "quiet_luxury" for signal in profile.preferred_style_profiles)
        assert any(signal.value == "neutral_palette" for signal in profile.preferred_color_harmonies)

    def test_learns_explicit_conversation_feedback(self) -> None:
        shoe_id = uuid4()
        now = datetime.now(timezone.utc)
        service = PreferenceLearningService()
        profile = service.build_profile(
            PreferenceLearningInput(
                garments=[
                    GarmentLearningSnapshot(
                        id=shoe_id,
                        name="Black Heels",
                        category="shoes",
                        color="black",
                    )
                ],
                conversation_history=[
                    ConversationHistoryEntry(
                        role="assistant",
                        content="Here is your outfit.",
                        created_at=now - timedelta(minutes=1),
                        outfit_generated=True,
                        generated_outfit_item_ids=[shoe_id],
                    ),
                    ConversationHistoryEntry(
                        role="user",
                        content="I don't wear heels.",
                        created_at=now,
                    ),
                ],
            )
        )

        assert any(signal.value == "heels" for signal in profile.disliked_shoe_categories)

    def test_recent_behaviour_increases_confidence(self) -> None:
        service = PreferenceLearningService()
        older = datetime.now(timezone.utc) - timedelta(days=120)
        recent = datetime.now(timezone.utc)
        first = service.build_profile(
            PreferenceLearningInput(
                stored_preferences={"favorite_colors": ["navy"]},
                reference_time=older,
            )
        )
        refreshed = service.build_profile(
            PreferenceLearningInput(
                stored_preferences={"favorite_colors": ["navy"]},
                conversation_history=[
                    ConversationHistoryEntry(
                        role="user",
                        content="I prefer navy.",
                        created_at=recent,
                    )
                ],
                reference_time=recent,
            )
        )

        assert refreshed.favorite_colors[0].confidence >= first.favorite_colors[0].confidence

    def test_maps_profile_to_learned_context(self) -> None:
        service = PreferenceLearningService()
        profile = UserPreferenceProfile(
            favorite_colors=[_signal("navy")],
            preferred_style_profiles=[_signal("quiet_luxury")],
        )
        learned = service.to_learned_context(profile)

        assert learned.is_placeholder is False
        assert learned.source == "preference_learning"
        assert "navy" in learned.favorite_colors


class TestUserPreferenceEvaluator:
    """Personalization remains one scoring dimension driven by the profile."""

    def test_scores_candidate_with_confidence_weighted_profile(self) -> None:
        evaluator = UserPreferenceEvaluator()
        profile = UserPreferenceProfile(
            favorite_colors=[_signal("cream", confidence=0.9)],
            preferred_style_profiles=[_signal("quiet_luxury", confidence=0.85)],
        )
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.8,
            items=[
                {"name": "Cream Trousers", "category": "pants", "color": "cream", "style": "quiet luxury"},
            ],
        )
        context = CandidateEvaluationContext(
            user_preference_profile=profile,
            favorite_colors=["cream"],
            favorite_styles=["quiet_luxury"],
        )

        result = evaluator.evaluate(candidate, context)

        assert result.score > 6.8
        assert any("preferred" in note.lower() for note in result.explanation.split("."))
        assert any("Favorite color" in principle.principle for principle in result.applied_principles)

    def test_penalizes_disliked_shoe_category(self) -> None:
        evaluator = UserPreferenceEvaluator()
        profile = UserPreferenceProfile(
            disliked_shoe_categories=[_signal("heels", confidence=0.9)],
        )
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.8,
            items=[{"name": "Black Heels", "category": "shoes", "color": "black"}],
        )
        context = CandidateEvaluationContext(user_preference_profile=profile)

        result = evaluator.evaluate(candidate, context)

        assert result.score < 6.8
        assert "heels" in result.explanation.lower()

    def test_generated_unfavorited_outfit_is_not_preference_evidence(self) -> None:
        black_id = uuid4()
        service = PreferenceLearningService()
        profile = service.build_profile(
            PreferenceLearningInput(
                garments=[
                    GarmentLearningSnapshot(
                        id=black_id,
                        name="Black Dress",
                        category="dress",
                        color="black",
                    )
                ],
                outfits=[
                    OutfitLearningSnapshot(
                        id=uuid4(),
                        is_favorite=False,
                        generated_by="adelle",
                        color_strategy="monochrome",
                        item_ids=(black_id,),
                    )
                ],
            )
        )
        assert not any(signal.value == "black" for signal in profile.favorite_colors)


def test_hebrew_preferences_are_stored_as_tokens_not_raw_text() -> None:
    service = PreferenceLearningService()
    profile = service.build_profile(
        PreferenceLearningInput(
            conversation_history=[
                ConversationHistoryEntry(role="user", content="אני לא אוהבת אדום"),
                ConversationHistoryEntry(role="user", content="אני מעדיפה מוקסינים"),
                ConversationHistoryEntry(role="user", content="בלי עקבים"),
                ConversationHistoryEntry(role="user", content="לא אוהבת ברוקולי"),
            ]
        )
    )
    assert "red" in profile.flatten_disliked_colors()
    assert "red" not in profile.flatten_favorite_colors()
    assert any(signal.value == "loafers" for signal in profile.favorite_shoe_categories)
    assert any(signal.value == "heels" for signal in profile.disliked_shoe_categories)
    assert "ברוקולי" not in profile.model_dump_json()


def test_prompt_taste_keeps_colors_and_drops_garment_ids() -> None:
    from app.ai.providers.personal_brain import taste_for_prompt

    taste = taste_for_prompt(
        UserPreferenceProfile(
            favorite_colors=[_signal("navy")],
            frequently_selected_garment_ids=[_signal(str(uuid4()))],
        )
    )
    assert taste == {"colors": ["navy"]}
