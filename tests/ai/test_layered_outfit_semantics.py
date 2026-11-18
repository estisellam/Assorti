"""Regression coverage for V2 layer semantics and grounded soft scoring."""

from uuid import uuid4

from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_outfit_breakdown
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeItemContext, WardrobeSummary


def _item(
    name: str,
    *,
    bucket: str,
    subtype: str | None = None,
    layer_role: str | None = None,
    pattern: str | None = None,
    pattern_scale: str | None = None,
    material: str | None = None,
    texture: str | None = None,
    fit: str | None = None,
    silhouette: str | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=bucket.title(),
        color="navy",
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket=bucket,
            subcategory=subtype,
            layer_role=layer_role,
            pattern=pattern,
            pattern_scale=pattern_scale,
            material=material,
            texture=texture,
            fit=fit,
            silhouette=silhouette,
        ),
    )


def _wardrobe(*items: WardrobeItemContext) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
    )


def _colored_item(
    name: str,
    *,
    bucket: str,
    color: str,
    subtype: str | None = None,
    saturation: str | None = None,
    brightness: str | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=bucket.title(),
        color=color,
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket=bucket,
            subcategory=subtype,
            primary_color=color,
            saturation=saturation,
            brightness=brightness,
        ),
    )


def test_valid_layering_allows_only_canonical_base_plus_mid() -> None:
    tee = _item("Tee", bucket="top", subtype="t_shirt")
    sweater = _item("Sweater", bucket="top", subtype="sweater")
    bottom = _item("Jeans", bucket="bottom", subtype="jeans")
    assert validate_outfit_structure((tee, sweater, bottom))[0] is True


def test_common_semantic_layer_pairs_are_valid() -> None:
    bottom = _item("Jeans", bucket="bottom", subtype="jeans")
    dress = _item("Dress", bucket="dress", subtype="midi_dress")
    valid_pairs = [
        (_item("Tee", bucket="top", subtype="t_shirt"), _item("Cardigan", bucket="top", subtype="cardigan")),
        (_item("Tank", bucket="top", subtype="tank"), _item("Cardigan", bucket="top", subtype="cardigan")),
        (_item("Shirt", bucket="top", subtype="shirt"), _item("Sweater", bucket="top", subtype="sweater")),
        (_item("Blouse", bucket="top", subtype="blouse"), _item("Blazer", bucket="outer", subtype="blazer")),
    ]
    for base, layer in valid_pairs:
        assert validate_outfit_structure((base, layer, bottom))[0] is True

    jacket = _item("Jacket", bucket="outer", subtype="jacket")
    assert validate_outfit_structure((dress, jacket))[0] is True


def test_conflicting_base_tops_remain_hard_invalid() -> None:
    tee = _item("Tee", bucket="top", subtype="t_shirt")
    blouse = _item("Blouse", bucket="top", subtype="blouse")
    bottom = _item("Jeans", bucket="bottom", subtype="jeans")
    valid, reasons = validate_outfit_structure((tee, blouse, bottom))
    assert valid is False
    assert "incompatible_top_layers" in reasons


def test_conflicting_standalone_tops_remain_invalid() -> None:
    shirt = _item("Shirt", bucket="top", subtype="shirt")
    blouse = _item("Blouse", bucket="top", subtype="blouse")
    bottom = _item("Jeans", bucket="bottom", subtype="jeans")
    valid, reasons = validate_outfit_structure((shirt, blouse, bottom))
    assert valid is False
    assert "incompatible_top_layers" in reasons


def test_generator_builds_layered_candidate_from_canonical_roles() -> None:
    shirt = _item("Shirt", bucket="top", subtype="shirt", layer_role="base")
    sweater = _item("Sweater", bucket="top", subtype="sweater", layer_role="mid")
    trousers = _item("Trousers", bucket="bottom", subtype="trousers")
    shoes = _item("Loafers", bucket="shoe", subtype="loafer")
    candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=_wardrobe(shirt, sweater, trousers, shoes),
        occasion="work",
        season="autumn",
        style=None,
        limit=12,
    )
    assert any({shirt.id, sweater.id, trousers.id, shoes.id}.issubset(candidate.item_ids) for candidate in candidates)


def test_generator_builds_dress_with_semantic_layer() -> None:
    dress = _item("Slip dress", bucket="dress", subtype="slip_dress")
    jacket = _item("Jacket", bucket="outer", subtype="jacket", material="denim")
    shoes = _item("Loafers", bucket="shoe", subtype="loafer")
    candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=_wardrobe(dress, jacket, shoes),
        occasion="dinner",
        season="autumn",
        style=None,
        limit=12,
    )
    assert any({dress.id, jacket.id, shoes.id}.issubset(candidate.item_ids) for candidate in candidates)


def test_pattern_texture_and_silhouette_scores_use_known_metadata_only() -> None:
    fitted_floral = _item(
        "Floral tee",
        bucket="top",
        subtype="t_shirt",
        pattern="floral",
        pattern_scale="subtle",
        material="knit",
        fit="fitted",
    )
    wide_denim = _item(
        "Wide jeans",
        bucket="bottom",
        subtype="wide_leg_trousers",
        material="denim",
        fit="oversized",
    )
    breakdown = score_outfit_breakdown((fitted_floral, wide_denim), OutfitScoringContext())
    assert breakdown["pattern_balance"] > 0
    assert breakdown["texture_harmony"] > 0
    assert breakdown["silhouette_balance"] > 0


def test_unknown_semantic_metadata_is_neutral_not_invalid() -> None:
    top = _item("Plain top", bucket="top")
    bottom = _item("Plain bottom", bucket="bottom")
    breakdown = score_outfit_breakdown((top, bottom), OutfitScoringContext())
    assert "pattern_balance" not in breakdown
    assert "texture_harmony" not in breakdown
    assert "silhouette_balance" not in breakdown
    assert validate_outfit_structure((top, bottom))[0] is True


def test_known_semantics_change_candidate_ranking() -> None:
    tee = _item("Fitted tee", bucket="top", subtype="t_shirt", fit="fitted", pattern="stripe", pattern_scale="subtle")
    cardigan = _item("Knit cardigan", bucket="top", subtype="cardigan", material="knit", texture="ribbed")
    plain_top = _item("Plain top", bucket="top", subtype="t_shirt")
    bottom = _item("Wide jeans", bucket="bottom", subtype="wide_leg_trousers", material="denim", fit="oversized")
    shoes = _item("Loafers", bucket="shoe", subtype="loafer")
    candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=_wardrobe(tee, cardigan, plain_top, bottom, shoes),
        occasion="casual",
        season="autumn",
        style=None,
        limit=8,
    )
    ranked_ids = [set(candidate.item_ids) for candidate in candidates]
    semantic = {tee.id, cardigan.id, bottom.id, shoes.id}
    plain = {plain_top.id, bottom.id, shoes.id}
    assert semantic in ranked_ids
    assert plain in ranked_ids
    assert ranked_ids.index(semantic) < ranked_ids.index(plain)


def test_personal_preference_can_rank_but_not_override_structure() -> None:
    preferred = _item("Silk blouse", bucket="top", subtype="blouse", material="silk", fit="fitted")
    invalid_base = _item("Base tee", bucket="top", subtype="t_shirt")
    invalid_other = _item("Base tank", bucket="top", subtype="tank")
    bottom = _item("Trousers", bucket="bottom", subtype="trousers")
    shoes = _item("Loafers", bucket="shoe", subtype="loafer")
    profile = UserPreferenceProfile(
        favorite_fabrics=[PreferenceSignal(value="silk", confidence=0.8, evidence_count=3)]
    )
    candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=_wardrobe(preferred, invalid_base, invalid_other, bottom, shoes).model_copy(
            update={"user_preference_profile": profile}
        ),
        occasion="work",
        season=None,
        style=None,
        limit=8,
    )
    assert candidates
    assert preferred.id in candidates[0].item_ids
    assert all(not {invalid_base.id, invalid_other.id}.issubset(candidate.item_ids) for candidate in candidates)


def test_complete_palette_ranks_dominant_neutral_accent_over_competing_saturated_related_colors() -> None:
    red_dress = _colored_item("Red dress", bucket="dress", subtype="midi_dress", color="red", saturation="high")
    beige_jacket = _colored_item("Beige jacket", bucket="outer", subtype="jacket", color="beige")
    black_shoes = _colored_item("Black shoes", bucket="shoe", subtype="loafer", color="black")
    red_bag = _colored_item("Red bag", bucket="bag", subtype="shoulder_bag", color="red", saturation="high")
    pink_heels = _colored_item("Pink heels", bucket="shoe", subtype="heel", color="pink", saturation="high", brightness="light")
    burgundy_bag = _colored_item("Burgundy bag", bucket="bag", subtype="shoulder_bag", color="burgundy", saturation="high", brightness="dark")

    coherent = score_outfit_breakdown((red_dress, beige_jacket, black_shoes, red_bag), OutfitScoringContext())
    competing = score_outfit_breakdown((red_dress, beige_jacket, pink_heels, burgundy_bag), OutfitScoringContext())
    assert coherent["complete_palette"] > competing["complete_palette"]


def test_intentional_tonal_red_burgundy_can_score_positive_when_values_are_separated() -> None:
    red_dress = _colored_item("Soft red dress", bucket="dress", subtype="midi_dress", color="red", saturation="muted", brightness="light")
    burgundy_bag = _colored_item("Deep burgundy bag", bucket="bag", subtype="shoulder_bag", color="burgundy", saturation="muted", brightness="dark")
    beige_shoes = _colored_item("Beige shoes", bucket="shoe", subtype="loafer", color="beige")

    breakdown = score_outfit_breakdown((red_dress, burgundy_bag, beige_shoes), OutfitScoringContext())
    assert breakdown["complete_palette"] > 0


def test_unknown_color_detail_remains_neutral() -> None:
    red_dress = _colored_item("Red dress", bucket="dress", subtype="midi_dress", color="red")
    burgundy_bag = _colored_item("Burgundy bag", bucket="bag", subtype="shoulder_bag", color="burgundy")

    breakdown = score_outfit_breakdown((red_dress, burgundy_bag), OutfitScoringContext())
    assert breakdown["complete_palette"] <= 0.35
