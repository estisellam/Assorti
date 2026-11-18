"""Japanese color theory helpers for deterministic styling intelligence."""

from __future__ import annotations

from app.ai.intelligence.color_utils import is_neutral, is_pastel, normalize_colors
from app.ai.intelligence.schemas import ScoreDimension

TRADITIONAL_JAPANESE_COLORS: frozenset[str] = frozenset(
    {
        "indigo",
        "ai",
        "beni",
        "red",
        "matcha",
        "green",
        "kincha",
        "tea",
        "sakura",
        "soft pink",
        "blush",
        "sumi",
        "charcoal",
        "gofun",
        "ivory",
        "cream",
        "khaki",
        "olive",
        "burgundy",
        "purple",
        "turquoise",
    }
)

KASANE_PAIRINGS: tuple[tuple[str, str], ...] = (
    ("indigo", "white"),
    ("indigo", "ivory"),
    ("beni", "black"),
    ("burgundy", "grey"),
    ("matcha", "cream"),
    ("olive", "beige"),
    ("charcoal", "blush"),
    ("navy", "soft pink"),
)

SEASONAL_JAPANESE_PALETTES: dict[str, frozenset[str]] = {
    "spring": frozenset({"sakura", "soft pink", "blush", "matcha", "light green", "ivory"}),
    "summer": frozenset({"indigo", "white", "ivory", "grey", "turquoise", "navy"}),
    "autumn": frozenset({"kincha", "brown", "burgundy", "olive", "rust", "cream"}),
    "winter": frozenset({"sumi", "charcoal", "black", "beni", "burgundy", "white"}),
}

_WARDROBE_TO_JAPANESE: dict[str, str] = {
    "navy": "indigo",
    "midnight navy": "indigo",
    "charcoal": "sumi",
    "black": "sumi",
    "ivory": "gofun",
    "cream": "gofun",
    "soft pink": "sakura",
    "blush": "sakura",
    "powder pink": "sakura",
    "olive": "matcha",
    "forest green": "matcha",
    "brown": "kincha",
    "rust": "kincha",
    "burgundy": "beni",
    "red": "beni",
}


class JapaneseColorEvaluator:
    """Evaluate palettes using Japanese color-design principles."""

    def map_to_japanese_palette(self, colors: list[str]) -> list[str]:
        mapped: list[str] = []
        for color in normalize_colors(colors):
            mapped.append(_WARDROBE_TO_JAPANESE.get(color, color))
        return mapped

    def matches_japanese_harmony(
        self,
        colors: list[str],
        *,
        season: str | None = None,
    ) -> bool:
        normalized = normalize_colors(colors)
        if len(normalized) < 2:
            return False
        japanese = self.map_to_japanese_palette(normalized)
        if sum(1 for color in japanese if color in TRADITIONAL_JAPANESE_COLORS) >= 2:
            if self._has_kasane_pairing(normalized):
                return True
            if season and self._matches_seasonal_palette(japanese, season):
                return True
            if self._has_muted_layered_palette(normalized):
                return True
        return False

    def evaluate(
        self,
        colors: list[str],
        *,
        season: str | None = None,
    ) -> tuple[ScoreDimension, str | None]:
        normalized = normalize_colors(colors)
        if not normalized:
            return (
                ScoreDimension(
                    score=5.0,
                    confidence=0.2,
                    missing_data=["item_colors"],
                    reasons=["No colors available for Japanese harmony analysis."],
                ),
                None,
            )

        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 6.0
        relationship: str | None = None
        japanese = self.map_to_japanese_palette(normalized)

        if self._has_kasane_pairing(normalized):
            score += 1.25
            applied_rules.append("kasane_layered_color_bonus")
            reasons.append("Palette suggests kasane-style layered color harmony.")
            relationship = "kasane_no_irome"

        if self._has_muted_layered_palette(normalized):
            score += 1.0
            applied_rules.append("shibui_muted_layer_bonus")
            reasons.append("Muted layered tones align with shibui restraint.")
            relationship = relationship or "shibui"

        if self._has_negative_space_balance(normalized):
            score += 0.75
            applied_rules.append("ma_negative_space_bonus")
            reasons.append("Neutral space supports one accent with ma-like balance.")
            relationship = relationship or "ma"

        if season and self._matches_seasonal_palette(japanese, season):
            score += 0.75
            applied_rules.append("seasonal_japanese_palette_bonus")
            reasons.append(f"Colors align with a {season.lower()} seasonal Japanese palette.")
            relationship = relationship or "seasonal_harmony"

        if self._has_wabi_sabi_tonal_quality(normalized):
            score += 0.5
            applied_rules.append("wabi_sabi_tonal_bonus")
            reasons.append("Tonal, imperfect balance reads wabi-sabi rather than loud contrast.")

        if self._has_iki_contrast(normalized):
            score += 0.5
            applied_rules.append("iki_restrained_contrast_bonus")
            reasons.append("Restrained contrast with urban polish suggests iki.")

        score = max(0.0, min(10.0, score))
        return (
            ScoreDimension(
                score=round(score, 2),
                confidence=0.7,
                reasons=reasons or ["Japanese harmony principles not strongly detected."],
                applied_rules=applied_rules,
                warnings=warnings,
            ),
            relationship,
        )

    @staticmethod
    def _has_kasane_pairing(colors: list[str]) -> bool:
        color_set = set(colors)
        for left, right in KASANE_PAIRINGS:
            if left in color_set and right in color_set:
                return True
        wardrobe_pairs = (("navy", "ivory"), ("navy", "white"), ("indigo", "cream"))
        for left, right in wardrobe_pairs:
            if left in color_set and right in color_set:
                return True
        return False

    @staticmethod
    def _has_muted_layered_palette(colors: list[str]) -> bool:
        muted = [color for color in colors if is_neutral(color) or is_pastel(color)]
        return len(muted) >= 2 and len(colors) >= 2

    @staticmethod
    def _has_negative_space_balance(colors: list[str]) -> bool:
        neutrals = [color for color in colors if is_neutral(color)]
        accents = [color for color in colors if not is_neutral(color)]
        return len(neutrals) >= 1 and len(accents) == 1

    @staticmethod
    def _matches_seasonal_palette(colors: list[str], season: str | None) -> bool:
        if season is None:
            return False
        palette = SEASONAL_JAPANESE_PALETTES.get(season.strip().lower())
        if palette is None:
            return False
        return sum(1 for color in colors if color in palette) >= 2

    @staticmethod
    def _has_wabi_sabi_tonal_quality(colors: list[str]) -> bool:
        return len(colors) >= 2 and all(is_neutral(color) or is_pastel(color) for color in colors)

    @staticmethod
    def _has_iki_contrast(colors: list[str]) -> bool:
        neutrals = [color for color in colors if is_neutral(color)]
        accents = [color for color in colors if not is_neutral(color)]
        return len(neutrals) >= 2 and len(accents) == 1
