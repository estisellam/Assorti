from app.ai.styling.garment_vocab import (
    LABEL_HE,
    canonicalize_edit_tokens,
    label_he,
    pattern_detail_allowed,
    reconcile_for_bucket,
    subtype_allowed,
    visible_edit_fields,
)


def test_hebrew_labels_cover_review_tokens() -> None:
    for token in (
        "ivory",
        "burgundy",
        "green",
        "solid",
        "stripe",
        "floral",
        "check",
        "print",
        "animal",
        "knit",
        "skirt",
        "maxi_dress",
        "turtleneck",
        "long",
        "mini",
    ):
        assert LABEL_HE[token]
        assert LABEL_HE[token] != token
        assert label_he(token) == LABEL_HE[token]


def test_unknown_token_does_not_leak_english() -> None:
    assert "weird_token" not in label_he("weird_token")
    assert label_he("weird_token") == "לא זוהה"


def test_legacy_capitalized_colors_display_without_crash() -> None:
    """Presentation-only casing/aliases; persisted tokens are unchanged."""
    from pathlib import Path

    labels = Path("mobile/src/components/wardrobe/garmentLabels.ts").read_text()
    assert "browen" in labels
    assert "Navy".lower() == "navy"
    assert LABEL_HE["navy"]
    assert LABEL_HE["red"]
    assert LABEL_HE["beige"]
    assert LABEL_HE["blue"]
    assert LABEL_HE["white"]
    assert LABEL_HE["green"]


def test_hebrew_is_not_canonical() -> None:
    cleaned = canonicalize_edit_tokens(
        {"engine_bucket": "dress", "primary_color": "בורדו", "material": "סריג", "pattern": "פסים"}
    )
    assert cleaned["primary_color"] is None
    assert cleaned["material"] is None
    assert cleaned["pattern"] is None
    assert cleaned["engine_bucket"] == "dress"


def test_category_filters_subtypes() -> None:
    assert subtype_allowed("dress", "maxi_dress")
    assert not subtype_allowed("dress", "skirt")
    assert subtype_allowed("shoe", "mule")
    assert not subtype_allowed("shoe", "slip_dress")


def test_changing_category_clears_incompatible_subtype_keeps_color_material() -> None:
    next_values = reconcile_for_bucket(
        {
            "engine_bucket": "bottom",
            "subcategory": "skirt",
            "primary_color": "gray",
            "material": "knit",
            "length": "mini",
            "sleeve_length": None,
        },
        "dress",
    )
    assert next_values["engine_bucket"] == "dress"
    assert next_values["subcategory"] is None
    assert next_values["primary_color"] == "gray"
    assert next_values["material"] == "knit"
    assert next_values["length"] == "mini"


def test_shoe_hides_sleeve_neckline_garment_length() -> None:
    fields = visible_edit_fields("shoe")
    assert "sleeve_length" not in fields
    assert "neckline" not in fields
    assert "length" not in fields
    assert "heel_category" in fields


def test_bag_hides_garment_only_fields() -> None:
    fields = visible_edit_fields("bag")
    assert "sleeve_length" not in fields
    assert "neckline" not in fields
    assert "length" not in fields
    assert "fit" not in fields


def test_dress_exposes_length_sleeve_neckline() -> None:
    fields = visible_edit_fields("dress")
    assert {"length", "sleeve_length", "neckline", "fit"} <= fields


def test_outer_cardigan_fields() -> None:
    fields = visible_edit_fields("outer")
    assert "sleeve_length" in fields
    assert "fit" in fields
    assert "heel_category" not in fields


def test_pattern_detail_requires_animal() -> None:
    assert pattern_detail_allowed("animal", "leopard")
    assert not pattern_detail_allowed("stripe", "leopard")
    assert pattern_detail_allowed("stripe", None)


def test_gray_knit_dress_regression_edit_path() -> None:
    predicted = {
        "engine_bucket": "bottom",
        "subcategory": "skirt",
        "primary_color": "gray",
        "material": "knit",
        "length": "mini",
    }
    after_category = reconcile_for_bucket(predicted, "dress")
    assert after_category["subcategory"] is None
    confirmed = canonicalize_edit_tokens(
        {
            **after_category,
            "subcategory": "maxi_dress",
            "length": "maxi",
            "sleeve_length": "long",
            "neckline": "turtleneck",
        }
    )
    assert confirmed["engine_bucket"] == "dress"
    assert confirmed["subcategory"] == "maxi_dress"
    assert confirmed["primary_color"] == "gray"
    assert confirmed["material"] == "knit"
    assert confirmed["length"] == "maxi"
    assert confirmed["sleeve_length"] == "long"
    assert confirmed["neckline"] == "turtleneck"
    assert confirmed["subcategory"] != "skirt"
