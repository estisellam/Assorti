"""Analyze garment images once at upload time."""

from __future__ import annotations

import base64
import inspect
import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from app.ai.gateway.base import LLMCompletionRequest, LLMGateway, LLMMessage
from app.ai.providers.vision import VisionProvider
from app.ai.schemas.garment_metadata import (
    GarmentFashionMetadata,
    ScoredValue,
    snapshot_prediction,
)
from app.ai.styling.garment_vocab import (
    COLORS,
    FITS,
    HEEL_CATEGORIES,
    LENGTHS,
    MATERIALS,
    LAYER_ROLES,
    NECKLINES,
    COLOR_DETAILS,
    PATTERN_DETAILS,
    OCCASIONS,
    PATTERNS,
    PATTERN_SCALES,
    SCENE_TYPES,
    SEASONS,
    SILHOUETTES,
    SLEEVES,
    STYLES,
    SUBTYPES,
    TEXTURES,
    default_layer_role,
    apply_bucket_field_rules,
    extract_detail,
    infer_engine_bucket,
    normalize_token,
    reject_placeholder,
)
from app.config.settings import settings
from app.models.clothing_item import ClothingItem

logger = logging.getLogger(__name__)

VISION_PROMPT_VERSION = "v7-judgment"

_ANALYSIS_PROMPT = """Garment-only analysis. Ignore faces, people, children, documents, rooms, and identity.
Do not infer race, health, religion, age, or other sensitive traits. No face recognition.
Minified JSON object only. No markdown. No prose. Visual facts only.
Use null if unseen. Never copy this text. Never invent. Only listed keys. One token per field unless marked array.
scene: single_garment|product_screenshot|worn_outfit|multiple_garments|uncertain
Category: A dress is a single one-piece garment covering both the torso and lower body. Do NOT classify a dress as a skirt or bottom. If the garment is one continuous piece from shoulder/chest to below the waist, set bucket to dress. A top, blouse, or shirt covers the upper body only (bucket top). A skirt covers the lower body only (bucket bottom, subtype skirt/mini_skirt/midi_skirt/maxi_skirt). Pants cover the lower body only and are not a skirt (bucket bottom, subtype jeans/trousers/wide_leg_trousers/leggings/shorts).
bucket: top|bottom|dress|shoe|outer|bag|belt|scarf|jewelry|hat|watch|sunglasses|other
subtype: t_shirt|shirt|blouse|tank|camisole|crop_top|polo|sweater|hoodie|vest|bodysuit|tunic|jeans|trousers|wide_leg_trousers|leggings|shorts|skirt|mini_skirt|midi_skirt|maxi_skirt|slip_dress|shirt_dress|mini_dress|midi_dress|maxi_dress|sneaker|loafer|boot|ankle_boot|heel|pump|flat|sandal|mule|slide|blazer|jacket|denim_jacket|leather_jacket|coat|trench|overshirt|cardigan|tote|shoulder_bag|crossbody|clutch|backpack|bucket_bag|socks|ankle_socks|crew_socks|knee_high_socks|tights|pantyhose|stockings|hosiery|gloves|hair_clip|headband|waist_belt|chain_belt|scarf|shawl|stole|necklace|earrings|bracelet|ring|brooch|cap|beanie|beret|sun_hat|watch|sunglasses
color: black|white|ivory|gray|navy|beige|brown|olive|blush|red|pink|blue|green|gold|silver|burgundy|cream|purple|yellow|orange|teal
color_detail: mint|sage|forest_green|emerald|light_blue|sky_blue|powder_blue|cobalt|royal_blue|charcoal|light_gray|dark_gray|dusty_pink|fuchsia|lavender|lilac|mauve|mustard|pale_yellow|rust|terracotta|taupe|camel|chocolate|espresso|turquoise, only if clearly visible, else null
secondary_colors: array of additional visible color families; exclude background, skin, shadows and lighting highlights
layer_role: base|mid|outer|standalone only when visually clear, else null
pattern: solid|stripe|check|plaid|floral|polka_dot|animal|geometric|abstract|graphic|text_logo|color_block|other
pattern_scale: subtle|medium|bold only when a pattern is clearly visible, else null
pattern_detail: leopard|zebra|snake only if pattern=animal else null
material: cotton|denim|knit|wool|linen|silk|satin|leather|suede|jersey|synthetic|mesh|velvet|other; use null if fiber is not visually supportable
texture: smooth|ribbed|chunky_knit|fine_knit|fuzzy|structured|washed|pleated|quilted|sheer|lace|crochet_open_knit|other only when visible
sleeve: sleeveless|short|three_quarter|long
neckline: crew|v_neck|scoop|turtleneck|collar
length: cropped|mini|midi|maxi|ankle|full|crew|knee_high|thigh_high only when visible
fit: slim|regular|oversized
silhouette: a_line|pencil|straight|flared|wrap|pleated|bodycon|shift|fit_and_flare|regular, shape/cut only when visually clear, else null
seasons: array of summer|winter|spring|fall|all_season from visible weight. Heavy coat, wool, or knit → winter,fall. Linen, shorts, or sleeveless → summer,spring. Ordinary cotton or denim → all_season. List every season it can be worn.
occasions: array of casual|work|formal|evening|everyday|travel. List every setting the cut can enter, not one exclusive label. Tee → casual,everyday. Blazer → work,evening. Gown → formal,evening.
style: minimalist|classic|romantic|edgy|streetwear|old_money|bohemian|sporty|glam, single best guess, else null
formality: integer 1-10 from the cut when the garment is visible. Tee 2, shirt 5, blazer 7, gown 9. 1=loungewear 10=black-tie.
shoe: sneaker|loafer|boot|heel|flat|sandal|mule|slingback
heel: flat|block|stiletto|kitten|wedge
conf: object with 0-1 floats keyed by bucket,color,heel,material (e.g. {"bucket":0.9}). Omit keys you are unsure of.
accents: extra visible colors from the color list only, or omit
Cues: mule=open back; slingback=heel strap; cardigan/jacket/coat=outer; socks/tights/hosiery/gloves=other, never bottom or shoe. Skirts are never dresses, even when flared/A-line. Never invent fiber percentages, denier, or brand. Formality and season are judgments from visible weight and cut. Omit unsupported attributes.
"""

class VisionResponseTruncatedError(RuntimeError):
    """Raised when the vision model's response was cut off before a full JSON object."""


class VisionCapableGateway(Protocol):
    """Gateway contract that supports optional image analysis."""

    def complete(self, request: LLMCompletionRequest) -> str:
        ...

    def complete_with_image(
        self,
        request: LLMCompletionRequest,
        *,
        image_base64: str,
        model: str | None = None,
        timing: dict[str, object] | None = None,
    ) -> str:
        ...


class GarmentAnalyzer:
    """Extract structured fashion metadata for a clothing item."""

    def __init__(
        self,
        *,
        llm_gateway: LLMGateway | None = None,
        vision_model: str | None = None,
        vision_provider: VisionProvider | None = None,
    ) -> None:
        self._llm_gateway = llm_gateway
        self._vision_model = vision_model
        self._vision_provider = vision_provider

    def analyze_image_bytes(
        self,
        image_bytes: bytes,
        *,
        hints: dict[str, Any] | None = None,
        timing: dict[str, object] | None = None,
    ) -> GarmentFashionMetadata:
        """Analyze raw garment image bytes without a persisted clothing item."""
        if self._vision_provider is None and (self._llm_gateway is None or not self._supports_vision()):
            raise RuntimeError("Vision analysis is unavailable.")
        payload, model, provider = self._extract_visual(image_bytes, timing=timing)
        parse_started = time.perf_counter()
        metadata = self._parse_payload(payload)
        if timing is not None:
            timing["normalization_ms"] = timing.get("normalization_ms") or int(
                (time.perf_counter() - parse_started) * 1000
            )
        return _finalize_vision_metadata(metadata, payload, model, provider)

    def analyze_item(
        self,
        item: ClothingItem,
        *,
        image_bytes: bytes | None = None,
        timing: dict[str, object] | None = None,
    ) -> GarmentFashionMetadata:
        """Analyze a garment using vision when available, otherwise legacy fields."""
        if image_bytes:
            if self._vision_provider is None and (
                self._llm_gateway is None or not self._supports_vision()
            ):
                raise RuntimeError("Vision analysis is unavailable.")
            return self._analyze_with_vision(item, image_bytes, timing=timing)
        return self._analyze_from_legacy_fields(item)

    def _supports_vision(self) -> bool:
        model = (self._vision_model or "").strip()
        return bool(model) and hasattr(self._llm_gateway, "complete_with_image")

    def _analyze_with_vision(
        self,
        item: ClothingItem,
        image_bytes: bytes,
        *,
        timing: dict[str, object] | None = None,
    ) -> GarmentFashionMetadata:
        payload, model, provider = self._extract_visual(image_bytes, timing=timing)
        normalization_started = time.perf_counter()
        metadata = self._parse_payload(payload)
        if timing is not None:
            timing["normalization_ms"] = int((time.perf_counter() - normalization_started) * 1000)
        return _finalize_vision_metadata(metadata, payload, model, provider)

    def _extract_visual(
        self,
        image_bytes: bytes,
        *,
        timing: dict[str, object] | None = None,
    ) -> tuple[dict[str, Any], str, str]:
        if self._vision_provider is not None:
            extraction = self._vision_provider.extract(image_bytes)
            return extraction.payload, extraction.model, extraction.provider
        assert self._llm_gateway is not None
        build_started = time.perf_counter()
        request = _vision_request()
        image_base64 = base64.b64encode(image_bytes).decode("ascii")
        if timing is not None:
            timing["ollama_image_bytes"] = len(image_bytes)
            timing["ollama_image_base64_chars"] = len(image_base64)
            timing["ollama_prompt_chars"] = sum(len(message.content) for message in request.messages)
            timing["ollama_request_build_ms"] = int((time.perf_counter() - build_started) * 1000)
        complete_with_image = self._llm_gateway.complete_with_image  # type: ignore[attr-defined]
        kwargs: dict[str, object] = {
            "image_base64": image_base64,
            "model": self._vision_model,
        }
        signature = inspect.signature(complete_with_image)
        if timing is not None and (
            "timing" in signature.parameters
            or any(
                parameter.kind is inspect.Parameter.VAR_KEYWORD
                for parameter in signature.parameters.values()
            )
        ):
            kwargs["timing"] = timing
        raw = complete_with_image(request, **kwargs)
        gateway_diagnostics = getattr(self._llm_gateway, "last_vision_diagnostics", None) or {}
        parse_started = time.perf_counter()
        try:
            payload = _parse_json_object(raw)
        except json.JSONDecodeError as exc:
            if gateway_diagnostics.get("truncation_confirmed") or gateway_diagnostics.get("ollama_done_reason") == "length":
                logger.error(
                    "garment_analysis_vision_truncated vision_num_ctx=%s vision_max_output_tokens=%s "
                    "prompt_eval_count=%s eval_count=%s",
                    settings.vision_num_ctx,
                    settings.vision_max_output_tokens,
                    gateway_diagnostics.get("ollama_prompt_eval_count"),
                    gateway_diagnostics.get("ollama_eval_count"),
                )
                raise VisionResponseTruncatedError(
                    "Vision response truncated (done_reason=length); increase "
                    "VISION_NUM_CTX or VISION_MAX_OUTPUT_TOKENS."
                ) from exc
            raise
        if timing is not None:
            timing["response_parse_ms"] = int((time.perf_counter() - parse_started) * 1000)
        return payload, self._vision_model or "vision", "ollama"

    def _analyze_from_legacy_fields(self, item: ClothingItem) -> GarmentFashionMetadata:
        tags = [str(tag) for tag in (item.tags or [])]
        style_profiles = [
            ScoredValue(value=tag.replace("_", " "), confidence=0.55)
            for tag in tags
            if tag
        ]
        seasons = [item.season.lower()] if item.season else []
        occasions = [item.occasion.lower()] if item.occasion else []
        return GarmentFashionMetadata(
            category=item.category.name if item.category else None,
            primary_color=(item.color or "").lower() or None,
            style_profiles=style_profiles,
            suitable_seasons=seasons,
            occasions=occasions,
            analyzed_at=datetime.now(timezone.utc).isoformat(),
            analysis_model="legacy_fields",
        )

    @staticmethod
    def _legacy_hint_payload(item: ClothingItem) -> dict[str, Any]:
        return {
            "name": item.name,
            "category": item.category.name if item.category else None,
            "color": item.color,
            "season": item.season,
            "occasion": item.occasion,
            "tags": item.tags or [],
        }

    @staticmethod
    def _parse_payload(payload: dict[str, Any]) -> GarmentFashionMetadata:
        style_profiles_raw = payload.get("style_profiles") or []
        style_profiles: list[ScoredValue] = []
        if isinstance(style_profiles_raw, list):
            for entry in style_profiles_raw:
                if isinstance(entry, dict) and entry.get("value"):
                    style_profiles.append(
                        ScoredValue(
                            value=str(entry["value"]),
                            confidence=float(entry.get("confidence") or 0.7),
                        )
                    )
                elif isinstance(entry, str) and entry.strip():
                    style_profiles.append(ScoredValue(value=entry.strip(), confidence=0.7))
        if not style_profiles:
            single_style = normalize_token(
                reject_placeholder(_label(payload.get("style"))), STYLES
            )
            if single_style:
                style_profiles.append(
                    ScoredValue(value=single_style.replace("_", " "), confidence=0.6)
                )

        field_confidence = _confidence_map(
            payload.get("conf") or payload.get("confidence") or payload.get("field_confidence")
        )
        field_confidence = {
            {"bucket": "engine_bucket", "color": "primary_color", "heel": "heel_category"}.get(key, key): value
            for key, value in field_confidence.items()
        }
        heel_category = normalize_token(
            _optional_str(_first(payload, "heel_category", "heel")),
            HEEL_CATEGORIES,
        )
        heel_conf = field_confidence.get("heel_category")
        if heel_category is not None and heel_conf is not None and heel_conf < 0.5:
            heel_category = None
        # Material-from-image is inherently less reliable than color/bucket, so cap
        # a model-reported confidence — but never synthesize one out of thin air;
        # a fabricated flat number is worse than showing no confidence at all.
        if "material" in field_confidence:
            field_confidence["material"] = min(field_confidence["material"], 0.55)

        raw_bucket = _label(_first(payload, "engine_bucket", "bucket", "category"))
        raw_subtype = reject_placeholder(_label(_first(payload, "subcategory", "subtype")))
        # Some real Qwen responses put a known subtype (e.g. coat) in bucket.
        # Recover only exact controlled tokens; do not guess from prose.
        if not raw_subtype:
            raw_subtype = normalize_token(raw_bucket, _all_subtypes())
        subcategory = normalize_token(raw_subtype, _all_subtypes())
        shoe_from_subtype = normalize_token(subcategory, SUBTYPES.get("shoe", frozenset()))
        shoe_from_field = normalize_token(
            reject_placeholder(_label(_first(payload, "shoe_type", "shoe"))),
            SUBTYPES.get("shoe", frozenset()),
        )
        shoe_type = shoe_from_subtype or shoe_from_field
        bag_type = normalize_token(
            reject_placeholder(_label(payload.get("bag_type"))) or subcategory,
            SUBTYPES.get("bag", frozenset()),
        )
        raw_color = reject_placeholder(_label(_first(payload, "primary_color", "color")))
        primary_color = normalize_token(raw_color, COLORS)
        color_detail = extract_detail(_label(payload.get("color_detail")), COLOR_DETAILS) or extract_detail(
            raw_color, COLOR_DETAILS
        )
        raw_pattern = reject_placeholder(_label(payload.get("pattern")))
        pattern = normalize_token(raw_pattern, PATTERNS)
        pattern_detail = extract_detail(
            _label(payload.get("pattern_detail")), PATTERN_DETAILS
        ) or extract_detail(raw_pattern, PATTERN_DETAILS)
        if pattern != "animal":
            pattern_detail = None
        if primary_color is None and raw_color and "," in raw_color:
            primary_color = normalize_token(raw_color.split(",")[0], COLORS)
        engine_bucket = infer_engine_bucket(
            explicit=raw_bucket,
            subtype=subcategory,
            shoe_type=shoe_type,
            bag_type=bag_type,
            raw_text_hints=(raw_bucket, raw_subtype),
        )
        layer_role = normalize_token(_optional_str(payload.get("layer_role")), LAYER_ROLES)
        layer_role = layer_role or default_layer_role(bucket=engine_bucket, subtype=subcategory)

        metadata = GarmentFashionMetadata(
            engine_bucket=engine_bucket,
            scene_type=normalize_token(_label(_first(payload, "scene_type", "scene")), SCENE_TYPES)
            or "uncertain",
            field_confidence=field_confidence,
            category=_optional_str(payload.get("category")),
            subcategory=subcategory,
            shoe_type=shoe_type,
            heel_category=heel_category,
            primary_color=primary_color,
            color_detail=color_detail,
            secondary_colors=_canonical_color_list(
                payload.get("secondary_colors"),
                payload.get("accents"),
                payload.get("accent_colors"),
                exclude=primary_color,
            ),
            accent_colors=_string_list(payload.get("accent_colors")),
            pattern=pattern,
            pattern_detail=pattern_detail,
            pattern_scale=normalize_token(_optional_str(payload.get("pattern_scale")), PATTERN_SCALES),
            material=normalize_token(_optional_str(payload.get("material")), MATERIALS),
            texture=normalize_token(_optional_str(payload.get("texture")), TEXTURES),
            layer_role=layer_role,
            silhouette=normalize_token(_optional_str(payload.get("silhouette")), SILHOUETTES),
            fit=normalize_token(_optional_str(payload.get("fit")), FITS),
            length=normalize_token(_optional_str(payload.get("length")), LENGTHS),
            sleeve_length=normalize_token(
                _optional_str(_first(payload, "sleeve_length", "sleeve")),
                SLEEVES,
            ),
            neckline=normalize_token(_optional_str(payload.get("neckline")), NECKLINES),
            closure_type=_optional_str(payload.get("closure_type")),
            heel_height=_optional_str(payload.get("heel_height")),
            toe_shape=_optional_str(payload.get("toe_shape")),
            bag_type=bag_type,
            jewelry_type=_optional_str(payload.get("jewelry_type")),
            style_profiles=style_profiles,
            suitable_seasons=_canonical_list(
                _first(payload, "suitable_seasons", "seasons"), SEASONS
            ),
            temperature_suitability=_string_list(payload.get("temperature_suitability")),
            occasions=_canonical_list(payload.get("occasions"), OCCASIONS),
            color_temperature=_optional_str(payload.get("color_temperature")),
            brightness=_optional_str(payload.get("brightness")),
            saturation=_optional_str(payload.get("saturation")),
            contrast=_optional_str(payload.get("contrast")),
            formality_score=_optional_int(_first(payload, "formality_score", "formality")),
            statement_piece=bool(payload.get("statement_piece") or False),
            boldness_score=_optional_int(payload.get("boldness_score")),
            versatility=_optional_str(payload.get("versatility")),
            compatibility_hints=_string_list(payload.get("compatibility_hints")),
            layering_compatible=bool(payload.get("layering_compatible", True)),
        )

        from app.ai.styling.current_suitability import refine_classification

        return refine_classification(metadata)


def load_item_image_bytes(image_path: str | None, *, user_id: UUID | None = None) -> bytes | None:
    """Load raw image bytes for a stored clothing item image."""
    if not image_path:
        return None
    from app.utils.clothing_item_image_storage import resolve_local_image_path, resolve_owned_image_path

    if user_id is not None:
        resolved = resolve_owned_image_path(image_path, user_id=user_id)
        return resolved.read_bytes() if resolved is not None and resolved.is_file() else None
    resolved = resolve_local_image_path(image_path)
    if resolved is not None and resolved.is_file():
        return resolved.read_bytes()
    path = Path(image_path)
    if path.is_file():
        return path.read_bytes()
    return None


def _vision_request() -> LLMCompletionRequest:
    return LLMCompletionRequest(
        messages=(LLMMessage(role="user", content=_ANALYSIS_PROMPT),),
        temperature=0.1,
        response_format="json",
        max_output_tokens=settings.vision_max_output_tokens,
        num_ctx=settings.vision_num_ctx,
    )


def _first(payload: dict[str, Any], *keys: str) -> object:
    for key in keys:
        if key in payload and payload[key] not in (None, ""):
            return payload[key]
    return None


def _parse_json_object(raw: str) -> dict[str, Any]:
    """Parse a JSON object from a vision model, ignoring markdown fences/prose."""
    from app.ai.garment_analysis.vision_diagnostics import log_response

    log_response(raw)
    text = (raw or "").strip()
    if not text:
        raise json.JSONDecodeError("empty vision response", raw or "", 0)
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        payload = json.loads(text)
        if isinstance(payload, dict):
            return payload
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        payload = json.loads(text[start : end + 1])
        if isinstance(payload, dict):
            return payload
    raise json.JSONDecodeError("vision response was not a JSON object", text, 0)


def _all_subtypes() -> frozenset[str]:
    values: set[str] = set()
    for group in SUBTYPES.values():
        values.update(group)
    return frozenset(values)


def _confidence_map(value: object) -> dict[str, float]:
    if not isinstance(value, dict):
        return {}
    mapped: dict[str, float] = {}
    for key, raw in value.items():
        try:
            mapped[str(key)] = max(0.0, min(1.0, float(raw)))
        except (TypeError, ValueError):
            continue
    return mapped


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _label(value: object) -> str | None:
    """String field values only; ignore numbers/bools leaked from conf."""
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return None
    return _optional_str(value)


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _canonical_color_list(*values: object, exclude: str | None = None) -> list[str]:
    found: list[str] = []
    for value in values:
        tokens: list[str] = []
        if isinstance(value, list):
            tokens = [str(entry) for entry in value]
        elif isinstance(value, str):
            tokens = [part.strip() for part in value.replace("|", ",").split(",")]
        for token in tokens:
            color = normalize_token(token, COLORS)
            if color and color != exclude and color not in found:
                found.append(color)
    return found


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(entry).strip() for entry in value if str(entry).strip()]


def _canonical_list(value: object, allowed: frozenset[str]) -> list[str]:
    """Normalize a list-ish vision field against a controlled vocabulary,
    dropping anything that doesn't match (no free-text leaking into the UI)."""
    if isinstance(value, str):
        value = [part.strip() for part in value.replace("|", ",").split(",")]
    if not isinstance(value, list):
        return []
    found: list[str] = []
    for entry in value:
        token = normalize_token(str(entry) if entry is not None else None, allowed)
        if token and token not in found:
            found.append(token)
    return found


def _apply_bucket_compatibility(metadata: GarmentFashionMetadata) -> GarmentFashionMetadata:
    """Drop attributes that cannot apply to the resolved engine bucket."""
    return GarmentFashionMetadata.model_validate(apply_bucket_field_rules(metadata.model_dump()))


def _finalize_vision_metadata(
    metadata: GarmentFashionMetadata,
    payload: dict[str, Any],
    model: str,
    provider: str,
) -> GarmentFashionMetadata:
    cleaned = _apply_bucket_compatibility(metadata)
    return cleaned.model_copy(
        update={
            "analyzed_at": datetime.now(timezone.utc).isoformat(),
            "analysis_model": model,
            "analysis_provider": provider,
            "vision_prompt_version": VISION_PROMPT_VERSION,
            "vision_raw": payload,
            "initial_prediction": snapshot_prediction(cleaned),
        }
    )
