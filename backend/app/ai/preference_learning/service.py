"""Deterministic preference learning from explicit and implicit user behaviour."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile, utc_now
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, LearnedPreferencesContext

_EXPLICIT_POSITIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:love|adore)\s+(?:this|the)\s+outfit\b", re.I),
    re.compile(r"\b(?:perfect|great|beautiful)\s+outfit\b", re.I),
    re.compile(r"\bthis\s+(?:look|outfit)\s+(?:is\s+)?(?:perfect|great|lovely)\b", re.I),
)

_EXPLICIT_NEGATIVE_COLOR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:don'?t|do not)\s+(?:like|wear)\s+(\w+)\b", re.I),
    re.compile(r"\b(?:hate|dislike)\s+(\w+)\b", re.I),
)

_PREFER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:prefer|usually wear|always wear)\s+(.+?)(?:\.|,|$)", re.I),
    re.compile(r"\bi\s+(?:prefer|like)\s+(.+?)(?:\.|,|$)", re.I),
)

_NO_HEELS_PATTERN = re.compile(r"\b(?:no|without|don'?t\s+wear)\s+heels?\b", re.I)
_LOAFERS_PATTERN = re.compile(r"\b(?:prefer|like|wear)\s+loafers?\b", re.I)

_HEBREW_NO_HEELS = re.compile(r"בלי\s+עקבים|לא\s+לובשת\s+עקבים|לא\s+לובש\s+עקבים")
_HEBREW_POSITIVE = re.compile(r"הלוק\s+מושלם|אהבתי\s+את\s+הלוק|מושלם\s+לי")
_HEBREW_DISLIKE = re.compile(r"לא\s+(?:אוהבת|אוהב|לובשת|לובש)\s+([^\s,.]+)")
_HEBREW_PREFER = re.compile(r"(?<!לא )(?:מעדיפה|מעדיף|אוהבת|אוהב)\s+([^\s,.]+)")
_HEBREW_COLORS = {
    "שחור": "black",
    "שחורה": "black",
    "לבן": "white",
    "לבנה": "white",
    "נייבי": "navy",
    "כחול": "blue",
    "כחולה": "blue",
    "אדום": "red",
    "אדומה": "red",
    "ורוד": "pink",
    "ורודה": "pink",
    "בז": "beige",
    "חום": "brown",
    "חומה": "brown",
    "אפור": "gray",
    "אפורה": "gray",
    "ירוק": "green",
    "ירוקה": "green",
    "בורדו": "burgundy",
    "קרם": "cream",
}
_HEBREW_SHOES = {
    "מוקסינים": "loafers",
    "מוקסין": "loafers",
    "סניקרס": "sneakers",
    "מגפיים": "boots",
    "שטוחות": "flats",
}


def _hebrew_token(word: str, table: dict[str, str]) -> str | None:
    """Map one Hebrew word to a canonical token. Unknown words are dropped."""
    cleaned = word.strip(" \t\"'.,").lower()
    return table.get(cleaned)


_KNOWN_COLORS = frozenset(
    {
        "black",
        "white",
        "navy",
        "beige",
        "cream",
        "red",
        "pink",
        "brown",
        "grey",
        "gray",
        "blue",
        "green",
        "neutral",
        "camel",
        "burgundy",
    }
)

_SHOE_HINTS: dict[str, str] = {
    "loafer": "loafers",
    "loafers": "loafers",
    "heel": "heels",
    "heels": "heels",
    "sneaker": "sneakers",
    "sneakers": "sneakers",
    "boot": "boots",
    "boots": "boots",
    "flat": "flats",
    "flats": "flats",
}

_ACCESSORY_HINTS: dict[str, str] = {
    "bag": "bags",
    "scarf": "scarves",
    "belt": "belts",
    "jewelry": "jewelry",
    "watch": "watches",
    "hat": "hats",
}


@dataclass
class GarmentLearningSnapshot:
    """Sanitized garment used for preference aggregation."""

    id: UUID
    name: str
    category: str
    color: str | None = None
    is_favorite: bool = False
    fashion_metadata: GarmentFashionMetadata | None = None
    updated_at: datetime | None = None


@dataclass
class OutfitLearningSnapshot:
    """Sanitized outfit used for preference aggregation."""

    id: UUID
    is_favorite: bool = False
    style_label: str | None = None
    color_strategy: str | None = None
    generated_by: str | None = None
    item_ids: tuple[UUID, ...] = ()
    updated_at: datetime | None = None


@dataclass
class PreferenceLearningInput:
    """Raw signals used to derive a user preference profile."""

    stored_preferences: dict[str, object] | None = None
    garments: list[GarmentLearningSnapshot] = field(default_factory=list)
    outfits: list[OutfitLearningSnapshot] = field(default_factory=list)
    conversation_history: list[ConversationHistoryEntry] = field(default_factory=list)
    reference_time: datetime | None = None


class PreferenceLearningService:
    """Aggregate explicit and implicit signals into a deterministic preference profile."""

    RECENCY_HALF_LIFE_DAYS = 90.0
    EXPLICIT_CONFIDENCE = 0.85
    IMPLICIT_CONFIDENCE = 0.55
    STRONG_IMPLICIT_CONFIDENCE = 0.72

    def build_profile(self, learning_input: PreferenceLearningInput) -> UserPreferenceProfile:
        """Build a confidence-weighted preference profile from behavioural signals."""
        now = learning_input.reference_time or utc_now()
        garments_by_id = {garment.id: garment for garment in learning_input.garments}

        favorite_colors: dict[str, PreferenceSignal] = {}
        disliked_colors: dict[str, PreferenceSignal] = {}
        favorite_shoes: dict[str, PreferenceSignal] = {}
        disliked_shoes: dict[str, PreferenceSignal] = {}
        favorite_accessories: dict[str, PreferenceSignal] = {}
        favorite_silhouettes: dict[str, PreferenceSignal] = {}
        favorite_fabrics: dict[str, PreferenceSignal] = {}
        preferred_styles: dict[str, PreferenceSignal] = {}
        preferred_harmonies: dict[str, PreferenceSignal] = {}
        selected_garments: dict[str, PreferenceSignal] = {}
        rejected_garments: dict[str, PreferenceSignal] = {}

        self._apply_stored_preferences(
            learning_input.stored_preferences,
            now=now,
            favorite_colors=favorite_colors,
            disliked_colors=disliked_colors,
            preferred_styles=preferred_styles,
        )

        garment_counts: Counter[str] = Counter()
        boldness_values: list[tuple[float, datetime]] = []
        formality_values: list[tuple[float, datetime]] = []
        layering_counts: list[tuple[int, datetime]] = []
        creativity_values: list[tuple[float, datetime]] = []

        for outfit in learning_input.outfits:
            # Recommendation exposure is not preference evidence.
            if not outfit.is_favorite:
                continue
            event_time = outfit.updated_at or now
            weight = self.STRONG_IMPLICIT_CONFIDENCE if outfit.is_favorite else self.IMPLICIT_CONFIDENCE
            if outfit.style_label:
                self._upsert_signal(
                    preferred_styles,
                    outfit.style_label.lower().replace(" ", "_"),
                    event_time=event_time,
                    weight=weight,
                    now=now,
                )
            if outfit.color_strategy:
                self._upsert_signal(
                    preferred_harmonies,
                    outfit.color_strategy.lower().replace(" ", "_"),
                    event_time=event_time,
                    weight=weight,
                    now=now,
                )

            outfit_garments = [
                garments_by_id[item_id]
                for item_id in outfit.item_ids
                if item_id in garments_by_id
            ]
            outer_count = sum(
                1 for garment in outfit_garments if engine_bucket(garment.category, garment.name) == "outer"
            )
            layering_counts.append((outer_count, event_time))

            for garment in outfit_garments:
                garment_key = str(garment.id)
                garment_counts[garment_key] += 2 if outfit.is_favorite else 1
                self._learn_from_garment(
                    garment,
                    event_time=event_time,
                    weight=weight,
                    now=now,
                    favorite_colors=favorite_colors,
                    favorite_shoes=favorite_shoes,
                    favorite_accessories=favorite_accessories,
                    favorite_silhouettes=favorite_silhouettes,
                    favorite_fabrics=favorite_fabrics,
                    preferred_styles=preferred_styles,
                )
                metadata = garment.fashion_metadata
                if metadata is None:
                    continue
                if metadata.boldness_score is not None:
                    boldness_values.append((float(metadata.boldness_score), event_time))
                if metadata.formality_score is not None:
                    formality_values.append((float(metadata.formality_score), event_time))

        for garment in learning_input.garments:
            if not garment.is_favorite:
                continue
            event_time = garment.updated_at or now
            self._learn_from_garment(
                garment,
                event_time=event_time,
                weight=self.STRONG_IMPLICIT_CONFIDENCE,
                now=now,
                favorite_colors=favorite_colors,
                favorite_shoes=favorite_shoes,
                favorite_accessories=favorite_accessories,
                favorite_silhouettes=favorite_silhouettes,
                favorite_fabrics=favorite_fabrics,
                preferred_styles=preferred_styles,
            )

        self._apply_conversation_feedback(
            learning_input.conversation_history,
            garments_by_id=garments_by_id,
            now=now,
            favorite_colors=favorite_colors,
            disliked_colors=disliked_colors,
            favorite_shoes=favorite_shoes,
            favorite_accessories=favorite_accessories,
            preferred_styles=preferred_styles,
            rejected_garments=rejected_garments,
            disliked_shoes=disliked_shoes,
        )

        for garment_id, count in garment_counts.most_common(12):
            if count < 2:
                continue
            garment = garments_by_id.get(UUID(garment_id))
            if garment is None:
                continue
            self._upsert_signal(
                selected_garments,
                garment_id,
                event_time=garment.updated_at or now,
                weight=min(0.9, self.IMPLICIT_CONFIDENCE + count * 0.05),
                now=now,
                evidence_increment=count,
            )

        return UserPreferenceProfile(
            favorite_colors=self._sorted_signals(favorite_colors),
            disliked_colors=self._sorted_signals(disliked_colors),
            favorite_shoe_categories=self._sorted_signals(favorite_shoes),
            disliked_shoe_categories=self._sorted_signals(disliked_shoes),
            favorite_accessories=self._sorted_signals(favorite_accessories),
            favorite_silhouettes=self._sorted_signals(favorite_silhouettes),
            favorite_fabrics=self._sorted_signals(favorite_fabrics),
            preferred_style_profiles=self._sorted_signals(preferred_styles),
            preferred_color_harmonies=self._sorted_signals(preferred_harmonies),
            preferred_creativity_level=self._aggregate_scalar(creativity_values, now=now),
            preferred_outfit_boldness=self._aggregate_scalar(boldness_values, now=now),
            preferred_layering_level=self._aggregate_scalar(
                [(float(value), timestamp) for value, timestamp in layering_counts],
                now=now,
            ),
            preferred_formality=self._aggregate_scalar(formality_values, now=now),
            frequently_selected_garment_ids=self._sorted_signals(selected_garments),
            frequently_rejected_garment_ids=self._sorted_signals(rejected_garments),
        )

    def to_learned_context(self, profile: UserPreferenceProfile) -> LearnedPreferencesContext:
        """Map a preference profile into the legacy learned-preferences context shape."""
        return LearnedPreferencesContext(
            favorite_colors=profile.flatten_favorite_colors(),
            preferred_style_profile_ids=profile.flatten_preferred_styles(),
            dismissed_colors=profile.flatten_disliked_colors(),
            frequently_saved_categories=[
                signal.value
                for signal in sorted(
                    profile.favorite_accessories,
                    key=lambda entry: entry.confidence,
                    reverse=True,
                )[:5]
            ],
            repeatedly_selected_garment_ids=[
                signal.value for signal in profile.frequently_selected_garment_ids[:12]
            ],
            is_placeholder=not profile.has_signals(),
            source="preference_learning",
        )

    def _apply_stored_preferences(
        self,
        stored: dict[str, object] | None,
        *,
        now: datetime,
        favorite_colors: dict[str, PreferenceSignal],
        disliked_colors: dict[str, PreferenceSignal],
        preferred_styles: dict[str, PreferenceSignal],
    ) -> None:
        if not stored:
            return
        for color in self._normalize_list(stored.get("favorite_colors")):
            self._upsert_signal(
                favorite_colors,
                color.lower(),
                event_time=now,
                weight=self.EXPLICIT_CONFIDENCE,
                now=now,
            )
        for color in self._normalize_list(stored.get("avoided_colors")):
            self._upsert_signal(
                disliked_colors,
                color.lower(),
                event_time=now,
                weight=self.EXPLICIT_CONFIDENCE,
                now=now,
            )
        for style in self._normalize_list(stored.get("favorite_styles")):
            self._upsert_signal(
                preferred_styles,
                style.lower().replace(" ", "_"),
                event_time=now,
                weight=self.EXPLICIT_CONFIDENCE,
                now=now,
            )
        learned = stored.get("adele_learned")
        if isinstance(learned, list):
            for entry in learned:
                if not isinstance(entry, dict):
                    continue
                if entry.get("suppressed"):
                    continue
                if entry.get("dimension") != "color":
                    continue
                value = str(entry.get("value") or "").lower()
                if not value:
                    continue
                count = int(entry.get("evidence_count") or 1)
                weight = 0.2 * count
                if entry.get("confirmed"):
                    weight = max(weight, self.EXPLICIT_CONFIDENCE)
                target = favorite_colors if entry.get("direction") == "prefer" else disliked_colors
                self._upsert_signal(target, value, event_time=now, weight=min(0.9, weight), now=now)

    def _learn_from_garment(
        self,
        garment: GarmentLearningSnapshot,
        *,
        event_time: datetime,
        weight: float,
        now: datetime,
        favorite_colors: dict[str, PreferenceSignal],
        favorite_shoes: dict[str, PreferenceSignal],
        favorite_accessories: dict[str, PreferenceSignal],
        favorite_silhouettes: dict[str, PreferenceSignal],
        favorite_fabrics: dict[str, PreferenceSignal],
        preferred_styles: dict[str, PreferenceSignal],
    ) -> None:
        if garment.color:
            self._upsert_signal(
                favorite_colors,
                garment.color.lower(),
                event_time=event_time,
                weight=weight,
                now=now,
            )

        bucket = engine_bucket(garment.category, garment.name)
        if bucket == "shoe":
            shoe_label = self._infer_shoe_category(garment)
            if shoe_label:
                self._upsert_signal(
                    favorite_shoes,
                    shoe_label,
                    event_time=event_time,
                    weight=weight,
                    now=now,
                )
        if bucket in _ACCESSORY_HINTS.values() or bucket in {"bag", "belt", "scarf", "jewelry", "hat", "watch"}:
            self._upsert_signal(
                favorite_accessories,
                bucket,
                event_time=event_time,
                weight=weight,
                now=now,
            )

        metadata = garment.fashion_metadata
        if metadata is None:
            return
        if metadata.material:
            self._upsert_signal(
                favorite_fabrics,
                metadata.material.lower(),
                event_time=event_time,
                weight=weight,
                now=now,
            )
        if metadata.fit:
            self._upsert_signal(
                favorite_silhouettes,
                metadata.fit.lower(),
                event_time=event_time,
                weight=weight,
                now=now,
            )
        top_style = metadata.top_style()
        if top_style:
            self._upsert_signal(
                preferred_styles,
                top_style,
                event_time=event_time,
                weight=weight,
                now=now,
            )

    def _apply_conversation_feedback(
        self,
        history: list[ConversationHistoryEntry],
        *,
        garments_by_id: dict[UUID, GarmentLearningSnapshot],
        now: datetime,
        favorite_colors: dict[str, PreferenceSignal],
        disliked_colors: dict[str, PreferenceSignal],
        favorite_shoes: dict[str, PreferenceSignal],
        favorite_accessories: dict[str, PreferenceSignal],
        preferred_styles: dict[str, PreferenceSignal],
        rejected_garments: dict[str, PreferenceSignal],
        disliked_shoes: dict[str, PreferenceSignal],
    ) -> None:
        last_generated_ids: tuple[UUID, ...] = ()
        for entry in history:
            event_time = entry.created_at or now
            if entry.role == "assistant" and entry.generated_outfit_item_ids:
                last_generated_ids = tuple(entry.generated_outfit_item_ids)

            if entry.role != "user":
                continue
            text = entry.content.strip()
            lowered = text.lower()

            if any(pattern.search(text) for pattern in _EXPLICIT_POSITIVE_PATTERNS):
                for item_id in last_generated_ids:
                    garment = garments_by_id.get(item_id)
                    if garment is None:
                        continue
                    self._learn_from_garment(
                        garment,
                        event_time=event_time,
                        weight=self.EXPLICIT_CONFIDENCE,
                        now=now,
                        favorite_colors=favorite_colors,
                        favorite_shoes=favorite_shoes,
                        favorite_accessories=favorite_accessories,
                        favorite_silhouettes={},
                        favorite_fabrics={},
                        preferred_styles=preferred_styles,
                    )

            if _NO_HEELS_PATTERN.search(text):
                self._upsert_signal(
                    disliked_shoes,
                    "heels",
                    event_time=event_time,
                    weight=self.EXPLICIT_CONFIDENCE,
                    now=now,
                )

            if _HEBREW_NO_HEELS.search(text) or _HEBREW_POSITIVE.search(text):
                if _HEBREW_NO_HEELS.search(text):
                    self._upsert_signal(
                        disliked_shoes,
                        "heels",
                        event_time=event_time,
                        weight=self.EXPLICIT_CONFIDENCE,
                        now=now,
                    )
                if _HEBREW_POSITIVE.search(text):
                    for item_id in last_generated_ids:
                        garment = garments_by_id.get(item_id)
                        if garment is None:
                            continue
                        self._learn_from_garment(
                            garment,
                            event_time=event_time,
                            weight=self.EXPLICIT_CONFIDENCE,
                            now=now,
                            favorite_colors=favorite_colors,
                            favorite_shoes=favorite_shoes,
                            favorite_accessories=favorite_accessories,
                            favorite_silhouettes={},
                            favorite_fabrics={},
                            preferred_styles=preferred_styles,
                        )
            for pattern, sink, table in (
                (_HEBREW_DISLIKE, disliked_colors, _HEBREW_COLORS),
                (_HEBREW_PREFER, favorite_shoes, _HEBREW_SHOES),
            ):
                match = pattern.search(text)
                if match is None:
                    continue
                token = _hebrew_token(match.group(1), table)
                if token is None and sink is disliked_colors:
                    token = _hebrew_token(match.group(1), _HEBREW_COLORS)
                if token is None:
                    continue
                self._upsert_signal(
                    sink,
                    token,
                    event_time=event_time,
                    weight=self.EXPLICIT_CONFIDENCE,
                    now=now,
                )
            prefer = _HEBREW_PREFER.search(text)
            if prefer is not None:
                color = _hebrew_token(prefer.group(1), _HEBREW_COLORS)
                if color is not None:
                    self._upsert_signal(
                        favorite_colors,
                        color,
                        event_time=event_time,
                        weight=self.EXPLICIT_CONFIDENCE,
                        now=now,
                    )

            if _LOAFERS_PATTERN.search(text):
                self._upsert_signal(
                    favorite_shoes,
                    "loafers",
                    event_time=event_time,
                    weight=self.EXPLICIT_CONFIDENCE,
                    now=now,
                )

            for pattern in _EXPLICIT_NEGATIVE_COLOR_PATTERNS:
                match = pattern.search(text)
                if not match:
                    continue
                token = match.group(1).lower()
                if token in _KNOWN_COLORS:
                    self._upsert_signal(
                        disliked_colors,
                        token,
                        event_time=event_time,
                        weight=self.EXPLICIT_CONFIDENCE,
                        now=now,
                    )

            for pattern in _PREFER_PATTERNS:
                match = pattern.search(text)
                if not match:
                    continue
                phrase = match.group(1).lower()
                for hint, label in _SHOE_HINTS.items():
                    if hint in phrase:
                        self._upsert_signal(
                            favorite_shoes,
                            label,
                            event_time=event_time,
                            weight=self.EXPLICIT_CONFIDENCE,
                            now=now,
                        )
                for hint, label in _ACCESSORY_HINTS.items():
                    if hint in phrase:
                        self._upsert_signal(
                            favorite_accessories,
                            label,
                            event_time=event_time,
                            weight=self.EXPLICIT_CONFIDENCE,
                            now=now,
                        )
                for color in _KNOWN_COLORS:
                    if color in phrase:
                        self._upsert_signal(
                            favorite_colors,
                            color,
                            event_time=event_time,
                            weight=self.EXPLICIT_CONFIDENCE,
                            now=now,
                        )

            if any(token in lowered for token in ("different", "not this", "try again", "another option")):
                for item_id in last_generated_ids:
                    self._upsert_signal(
                        rejected_garments,
                        str(item_id),
                        event_time=event_time,
                        weight=self.IMPLICIT_CONFIDENCE,
                        now=now,
                    )

    def _upsert_signal(
        self,
        bucket: dict[str, PreferenceSignal],
        value: str,
        *,
        event_time: datetime,
        weight: float,
        now: datetime,
        evidence_increment: int = 1,
    ) -> None:
        normalized = value.strip().lower()
        if not normalized:
            return
        existing = bucket.get(normalized)
        if existing is None:
            bucket[normalized] = PreferenceSignal(
                value=normalized,
                confidence=min(0.95, weight),
                evidence_count=evidence_increment,
                last_updated=self._ensure_aware(event_time),
            )
            return

        recency_factor = self._recency_factor(existing.last_updated, now=now)
        merged_confidence = min(
            0.95,
            existing.confidence * recency_factor + weight * (1.0 - recency_factor * 0.35),
        )
        bucket[normalized] = PreferenceSignal(
            value=normalized,
            confidence=merged_confidence,
            evidence_count=existing.evidence_count + evidence_increment,
            last_updated=max(existing.last_updated, self._ensure_aware(event_time)),
        )

    @classmethod
    def _recency_factor(cls, last_updated: datetime, *, now: datetime) -> float:
        aware = cls._ensure_aware(last_updated)
        current = cls._ensure_aware(now)
        age_days = max(0.0, (current - aware).total_seconds() / 86400.0)
        return math.exp(-age_days / cls.RECENCY_HALF_LIFE_DAYS)

    @staticmethod
    def _ensure_aware(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @staticmethod
    def _sorted_signals(signals: dict[str, PreferenceSignal]) -> list[PreferenceSignal]:
        return sorted(signals.values(), key=lambda signal: signal.confidence, reverse=True)

    @classmethod
    def _aggregate_scalar(
        cls,
        values: list[tuple[float, datetime]],
        *,
        now: datetime,
    ) -> PreferenceSignal | None:
        if not values:
            return None
        weighted_total = 0.0
        weight_sum = 0.0
        latest = now
        for value, timestamp in values:
            aware = cls._ensure_aware(timestamp)
            weight = cls._recency_factor(aware, now=now)
            weighted_total += value * weight
            weight_sum += weight
            latest = max(latest, aware)
        if weight_sum <= 0:
            return None
        average = weighted_total / weight_sum
        return PreferenceSignal(
            value=str(round(average, 2)),
            confidence=min(0.9, 0.45 + weight_sum * 0.08),
            evidence_count=len(values),
            last_updated=latest,
        )

    @staticmethod
    def _normalize_list(value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(entry).strip() for entry in value if str(entry).strip()]

    @staticmethod
    def _infer_shoe_category(garment: GarmentLearningSnapshot) -> str | None:
        haystack = f"{garment.name} {garment.category}".lower()
        metadata = garment.fashion_metadata
        if metadata is not None:
            if metadata.heel_height:
                heel = metadata.heel_height.lower()
                if "flat" in heel:
                    return "flats"
                if "heel" in heel:
                    return "heels"
            if metadata.subcategory:
                haystack = f"{haystack} {metadata.subcategory.lower()}"
        for hint, label in _SHOE_HINTS.items():
            if hint in haystack:
                return label
        return "shoes"
