"""Tests for the garment vocabulary's bucket/category mapping (Phase 3.5x)."""

from app.ai.styling.garment_vocab import (
    category_slug_for,
    infer_engine_bucket,
    keyword_bucket_override,
)


class TestCategorySlugFor:
    def test_skirt_subtypes_get_their_own_category_not_bottoms(self) -> None:
        assert category_slug_for("bottom", "midi_skirt") == "skirts"
        assert category_slug_for("bottom", "mini_skirt") == "skirts"
        assert category_slug_for("bottom", "skirt") == "skirts"

    def test_non_skirt_bottoms_still_map_to_bottoms(self) -> None:
        assert category_slug_for("bottom", "jeans") == "bottoms"
        assert category_slug_for("bottom", None) == "bottoms"

    def test_bags_get_their_own_category_not_accessories(self) -> None:
        assert category_slug_for("bag", "tote") == "bags"

    def test_other_accessory_buckets_stay_under_accessories(self) -> None:
        assert category_slug_for("belt", "waist_belt") == "accessories"
        assert category_slug_for("jewelry", "necklace") == "accessories"

    def test_unknown_bucket_returns_none(self) -> None:
        assert category_slug_for(None, None) is None
        assert category_slug_for("not_a_bucket", None) is None


class TestKeywordBucketOverride:
    def test_skirt_substring_forces_bottom(self) -> None:
        assert keyword_bucket_override("dress", "a_line_skirt") == "bottom"
        assert keyword_bucket_override("skirt", None) == "bottom"

    def test_no_skirt_mention_returns_none(self) -> None:
        assert keyword_bucket_override("dress", "maxi_dress") is None
        assert keyword_bucket_override(None, None) is None


class TestInferEngineBucket:
    def test_a_skirt_never_resolves_to_dress_even_with_an_out_of_vocab_subtype(self) -> None:
        """Regression: owner reported a denim A-line midi skirt classified as
        Dresses. The model sometimes emits a bucket/subtype combination that
        doesn't exactly match the controlled SUBTYPES vocabulary (e.g.
        "a_line_skirt"), so the usual subtype-based override can't kick in.
        The keyword safety net must still force "bottom"."""
        bucket = infer_engine_bucket(
            explicit="dress",
            subtype=None,  # "a_line_skirt" failed exact-vocab normalization upstream
            raw_text_hints=("dress", "a_line_skirt"),
        )
        assert bucket == "bottom"

    def test_exact_subtype_match_still_overrides_a_wrong_bucket_guess(self) -> None:
        bucket = infer_engine_bucket(explicit="dress", subtype="midi_skirt")
        assert bucket == "bottom"

    def test_unrelated_garments_are_unaffected(self) -> None:
        assert infer_engine_bucket(explicit="dress", subtype="maxi_dress") == "dress"
        assert infer_engine_bucket(explicit="top", subtype="t_shirt") == "top"
