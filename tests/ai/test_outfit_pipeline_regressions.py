"""Regression tests for deterministic outfit pipeline safety nets."""

from uuid import uuid4

from app.ai.providers.exceptions import ProviderTimeoutError
from app.ai.providers.fashion import FashionHardConstraints, FashionPersonalContext, FashionPlanRequest, FashionReasoningProvider
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.recommendation.candidate_retrieval import pool_from_outfits
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_outfit_breakdown
from app.ai.recommendation.outfit_planner import OutfitPlanner, build_plan_request
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import parse_user_outfit_constraints
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeItemContext, WardrobeSummary
from app.ai.services.adelle_service import AdelleService
from app.ai.services.response_language import resolve_response_language
from app.ai.styling.styling_context import StylingContext


def _item(
    name: str,
    *,
    bucket: str,
    subtype: str | None = None,
    color: str = "navy",
    season: str | None = None,
    pattern: str | None = None,
    pattern_scale: str | None = None,
    pattern_detail: str | None = None,
    material: str | None = None,
    texture: str | None = None,
    layer_role: str | None = None,
    statement: bool = False,
    boldness: int | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=bucket.title(),
        color=color,
        season=season,
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket=bucket,
            subcategory=subtype,
            primary_color=color,
            pattern=pattern,
            pattern_scale=pattern_scale,
            pattern_detail=pattern_detail,
            material=material,
            texture=texture,
            layer_role=layer_role,
            statement_piece=statement,
            boldness_score=boldness,
            suitable_seasons=[season] if season else [],
        ),
    )


def _wardrobe(*items: WardrobeItemContext) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
    )


def test_hot_weather_rejects_clearly_warm_layered_candidates() -> None:
    sweater = _item("Olive wool sweater", bucket="top", subtype="sweater", material="wool", texture="chunky_knit", season="winter")
    jacket = _item("Dot wool jacket", bucket="outer", subtype="jacket", material="wool", layer_role="outer", pattern="polka_dot", pattern_scale="bold", season="winter")
    skirt = _item("Dot skirt", bucket="bottom", subtype="midi_skirt", pattern="polka_dot", pattern_scale="medium")
    shoes = _item("Zebra heel", bucket="shoe", subtype="heel", pattern="animal", pattern_detail="zebra", pattern_scale="bold")
    tank = _item("Cotton tank", bucket="top", subtype="tank", material="cotton", season="summer")

    constraints = parse_user_outfit_constraints("הולך להיות חם", wardrobe_items=[sweater, jacket, skirt, shoes, tank])
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(sweater, jacket, skirt, shoes, tank),
        occasion="casual",
        season="summer",
        style=None,
        user_constraints=constraints,
        limit=20,
    )

    assert constraints.temperature_intent == "hot"
    assert engine.last_diagnostics is not None
    assert engine.last_diagnostics.candidates_evaluated > engine.last_diagnostics.candidates_accepted
    assert "hot_weather_warm_layers" in engine.last_diagnostics.candidate_rejections or "hot_weather_heavy_outerwear" in engine.last_diagnostics.candidate_rejections
    assert all(not {sweater.id, jacket.id}.issubset(candidate.item_ids) for candidate in candidates)


def test_moderate_default_penalizes_multiple_strong_prints() -> None:
    dot_top = _item("Dot top", bucket="top", subtype="blouse", pattern="polka_dot", pattern_scale="bold", statement=True, boldness=8)
    dot_skirt = _item("Dot skirt", bucket="bottom", subtype="midi_skirt", pattern="polka_dot", pattern_scale="bold", statement=True, boldness=8)
    zebra_heels = _item("Zebra heels", bucket="shoe", subtype="heel", pattern="animal", pattern_detail="zebra", pattern_scale="bold", statement=True, boldness=8)
    plain_top = _item("White cotton tank", bucket="top", subtype="tank", color="white", material="cotton")
    plain_shoes = _item("Black flats", bucket="shoe", subtype="flat", color="black")

    noisy = score_outfit_breakdown((dot_top, dot_skirt, zebra_heels), OutfitScoringContext(creativity_level=3))
    coherent = score_outfit_breakdown((plain_top, dot_skirt, plain_shoes), OutfitScoringContext(creativity_level=3))

    assert noisy["pattern_compatibility"] < -2.0
    assert sum(coherent.values()) > sum(noisy.values())


class _TimeoutProvider(FashionReasoningProvider):
    name = "timeout"

    def compose(self, request: FashionPlanRequest):  # noqa: ANN001
        raise ProviderTimeoutError("timeout")


def test_provider_timeout_fallback_uses_valid_deterministic_candidate() -> None:
    dress = _item("Linen dress", bucket="dress", subtype="midi_dress", material="linen", season="summer")
    shoes = _item("Black flats", bucket="shoe", subtype="flat", color="black")
    candidate = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=_wardrobe(dress, shoes),
        occasion="casual",
        season="summer",
        style=None,
        limit=1,
    )[0]
    pool = pool_from_outfits([candidate], items_by_id={dress.id: dress, shoes.id: shoes})
    request = build_plan_request(
        styling=StylingContext(occasion="casual", season="summer"),
        constraints=FashionHardConstraints(require_footwear=True),
        personal=FashionPersonalContext(),
        user_intent="הולך להיות חם",
        response_language="he",
    )

    result = OutfitPlanner(_TimeoutProvider(), fallback_provider=DeterministicFashionProvider()).plan(
        pool=pool,
        request=request,
    )

    assert result.used_fallback is True
    assert result.candidate is not None
    assert set(result.candidate.item_ids) == {dress.id, shoes.id}


def test_malformed_text_after_outfit_selection_gets_localized_outfit_fallback() -> None:
    text = AdelleService._apply_response_contract(
        "I couldn't produce a useful answer this time. Please try again.",
        language="he",
        response_type="outfit_recommendation",
        has_outfit_ids=True,
    )

    assert "לא הצלחתי" not in text
    assert "הרכבתי" in text


def test_hebrew_request_with_english_app_locale_responds_in_english() -> None:
    resolution = resolve_response_language(content="הולך להיות חם", ui_locale="en")

    assert resolution.detected_message_language == "he"
    assert resolution.resolved_response_language == "en"


def test_english_request_with_hebrew_app_locale_responds_in_hebrew() -> None:
    resolution = resolve_response_language(content="It is going to be hot", ui_locale="he")

    assert resolution.detected_message_language == "en"
    assert resolution.resolved_response_language == "he"
