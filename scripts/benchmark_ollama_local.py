"""Opt-in local Ollama benchmark for Assorti reliability work.

This script uses synthetic fixtures only. It does not read or mutate production
data. Run manually with:

    DEBUG=false PYTHONPATH=backend .venv/bin/python scripts/benchmark_ollama_local.py --run
"""

from __future__ import annotations

import argparse
import base64
import json
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from app.ai.garment_analysis.analyzer import (
    _ANALYSIS_PROMPT,
    _parse_json_object,
    _vision_request,
)
from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
from app.ai.gateway.exceptions import (
    LLMResponseError,
    LLMTimeoutError,
)
from app.ai.gateway.ollama_gateway import build_ollama_gateway
from app.ai.providers.exceptions import ProviderTimeoutError
from app.ai.providers.fashion import FashionCandidateItem, FashionPlanRequest
from app.ai.providers.fashion_ollama import OllamaFashionProvider
from app.ai.styling.image_processor import normalize_garment_images
from app.config.settings import settings
from PIL import Image

TaskCallable = Callable[[], dict[str, object]]

_COMPACT_VISION_PROMPT = """Garment-only analysis. Return minified JSON only, no markdown.
Visual facts only. Use null if unseen.
Keys: scene,bucket,subtype,color,layer_role,pattern,pattern_scale,pattern_detail,material,texture,sleeve,neckline,length,fit,shoe,heel,conf,accents.
Allowed bucket: top,bottom,dress,shoe,outer,bag,belt,scarf,jewelry,hat,watch,sunglasses,other.
Allowed colors: black,white,ivory,gray,navy,beige,brown,olive,blush,red,pink,blue,green,gold,silver,burgundy,cream.
"""

_QUALITY_FIELDS = (
    "pattern_scale",
    "pattern_detail",
    "sleeve",
    "neckline",
    "length",
    "fit",
    "shoe",
    "heel",
    "conf",
    "accents",
    "scene",
    "bucket",
    "subtype",
    "color",
    "layer_role",
    "pattern",
    "material",
    "texture",
)
_PRODUCTION_VISION_TOKEN_BUDGET = 256
_TOKEN_VALIDATION_VARIANTS = (256, 192, 160)
_REQUIRED_VISION_FIELDS = (
    "scene",
    "bucket",
    "color",
    "layer_role",
    "pattern",
    "material",
    "texture",
)
_OPTIONAL_REVIEW_FIELDS = (
    "subtype",
    "sleeve",
    "neckline",
    "length",
    "fit",
    "shoe",
    "heel",
    "season",
    "suitable_seasons",
    "formality",
    "formality_score",
    "pattern_scale",
    "pattern_detail",
    "accents",
    "conf",
)


def _jpeg_fixture() -> bytes:
    image = Image.new("RGB", (640, 900), color=(230, 230, 224))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=82)
    return buffer.getvalue()


def _image_bytes(path: Path | None = None) -> bytes:
    if path is None:
        return _jpeg_fixture()
    return path.read_bytes()


def _resize_jpeg(content: bytes, *, edge: int, quality: int = 80) -> bytes:
    image = Image.open(BytesIO(content)).convert("RGB")
    longest = max(image.size)
    if longest > edge:
        scale = edge / float(longest)
        size = (max(1, int(image.size[0] * scale)), max(1, int(image.size[1] * scale)))
        image = image.resize(size, Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def _gateway():
    return build_ollama_gateway(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
        num_ctx=settings.ollama_num_ctx,
        keep_alive=settings.ollama_keep_alive,
    )


def _run_style_qa() -> dict[str, object]:
    gateway = _gateway()
    started = time.perf_counter()
    gateway.complete(
        LLMCompletionRequest(
            messages=(
                LLMMessage(
                    role="system",
                    content="Answer as Adèle, a concise fashion stylist. Return JSON.",
                ),
                LLMMessage(
                    role="user",
                    content='{"assistant_message":"איזה צבעים הולכים עם שמלה לבנה למסיבה?"}',
                ),
            ),
            max_output_tokens=120,
            num_ctx=1024,
            timeout_seconds=45,
            purpose="style_qa_benchmark",
        )
    )
    return _normalize_metrics(
        "style_qa",
        int((time.perf_counter() - started) * 1000),
        gateway.last_call or {},
    )


def _run_vision() -> dict[str, object]:
    gateway = _gateway()
    timing: dict[str, object] = {}
    started = time.perf_counter()
    image_bytes = _jpeg_fixture()
    gateway.complete_with_image(
        _vision_request(),
        image_base64=base64.b64encode(image_bytes).decode("ascii"),
        model=settings.ollama_vision_model or settings.ollama_model,
        keep_alive=settings.ollama_keep_alive,
        timing=timing,
    )
    timing["image_bytes"] = len(image_bytes)
    timing["image_base64_chars"] = len(base64.b64encode(image_bytes).decode("ascii"))
    timing["prompt_chars"] = len(_ANALYSIS_PROMPT)
    return _normalize_metrics(
        "vision", int((time.perf_counter() - started) * 1000), timing
    )


def _vision_experiment_request(
    *, prompt: str, max_output_tokens: int
) -> LLMCompletionRequest:
    return LLMCompletionRequest(
        messages=(LLMMessage(role="user", content=prompt),),
        temperature=0.1,
        response_format="json",
        max_output_tokens=max_output_tokens,
        num_ctx=1024,
        purpose="vision_benchmark_experiment",
    )


def _production_vision_request(*, max_output_tokens: int) -> LLMCompletionRequest:
    request = _vision_request()
    return LLMCompletionRequest(
        messages=request.messages,
        temperature=request.temperature,
        response_format=request.response_format,
        max_output_tokens=max_output_tokens,
        num_ctx=request.num_ctx,
        purpose=f"vision_token_validation_{max_output_tokens}",
    )


def _quality_score(
    payload: dict[str, Any], baseline: dict[str, Any] | None
) -> dict[str, object]:
    present = [
        field for field in _QUALITY_FIELDS if payload.get(field) not in (None, "", [])
    ]
    changed = (
        None
        if baseline is None
        else [
            field
            for field in dict.fromkeys((*_QUALITY_FIELDS, *payload, *baseline))
            if (field in payload) != (field in baseline)
            or payload.get(field) != baseline.get(field)
        ]
    )
    return {
        "filled_fields": len(present),
        "filled_field_names": present,
        "changed_vs_baseline": changed,
        "baseline_comparison_available": baseline is not None,
    }


def _load_ground_truth(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(
            "Ground truth JSON must be an object keyed by image filename or path."
        )
    result: dict[str, dict[str, Any]] = {}
    for key, value in data.items():
        if not isinstance(value, dict):
            raise ValueError(f"Ground truth for {key!r} must be an object.")
        result[str(key)] = value
    return result


def _ground_truth_for(
    image_path: Path, ground_truth: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    candidates = (
        str(image_path),
        image_path.name,
        image_path.stem,
    )
    for candidate in candidates:
        if candidate in ground_truth:
            return ground_truth[candidate]
    return None


def _semantic_comparison(
    payload: dict[str, Any], expected: dict[str, Any] | None
) -> dict[str, object]:
    missing_required = [
        field for field in _REQUIRED_VISION_FIELDS if field not in payload
    ]
    present_optional = [
        field
        for field in _OPTIONAL_REVIEW_FIELDS
        if payload.get(field) not in (None, "", [])
    ]
    uncertain = [
        field
        for field in (*_REQUIRED_VISION_FIELDS, *_OPTIONAL_REVIEW_FIELDS)
        if field in payload and payload[field] in (None, "", [])
    ]
    from app.ai.styling import garment_vocab as vocab

    vocab_fields = {
        "scene": vocab.SCENE_TYPES,
        "bucket": vocab.ENGINE_BUCKETS,
        "layer_role": vocab.LAYER_ROLES,
        "material": vocab.MATERIALS,
        "sleeve": vocab.SLEEVES,
        "neckline": vocab.NECKLINES,
        "length": vocab.LENGTHS,
        "fit": vocab.FITS,
        "pattern": vocab.PATTERNS,
    }
    invalid_value_fields = [
        field
        for field, allowed in vocab_fields.items()
        if payload.get(field) is not None
        and (not isinstance(payload[field], str) or payload[field] not in allowed)
    ]
    if payload.get("subtype") is not None:
        if not isinstance(payload["subtype"], str) or payload[
            "subtype"
        ] not in vocab.SUBTYPES.get(str(payload.get("bucket")), frozenset()):
            invalid_value_fields.append("subtype")
    accents = payload.get("accents")
    if accents is not None and (
        not isinstance(accents, list)
        or any(
            not isinstance(color, str) or color not in vocab.COLORS for color in accents
        )
    ):
        invalid_value_fields.append("accents")
    consistency_issues = []
    if payload.get("pattern") == "solid" and payload.get("pattern_scale") is not None:
        consistency_issues.append("solid_pattern_has_scale")
    if payload.get("pattern") != "animal" and payload.get("pattern_detail") is not None:
        consistency_issues.append("non_animal_pattern_has_animal_detail")
    if payload.get("bucket") == "top" and str(payload.get("subtype", "")).endswith(
        "_dress"
    ):
        consistency_issues.append("top_bucket_with_dress_subtype")
    if payload.get("conf") is not None and not isinstance(payload["conf"], dict):
        consistency_issues.append("confidence_must_be_per_field_object")
    disagreements: list[dict[str, object]] = []
    if expected:
        for field, expected_value in expected.items():
            actual = payload.get(field)
            if (
                expected_value not in (None, "", [])
                and actual not in (None, "", [])
                and actual != expected_value
            ):
                disagreements.append(
                    {"field": field, "expected": expected_value, "actual": actual}
                )
    return {
        "json_valid": True,
        "consistency_issues": consistency_issues,
        "invalid_value_fields": invalid_value_fields,
        "missing_required": missing_required,
        "uncertain_fields": uncertain,
        "schema_complete": not missing_required,
        "unexpected_fields": sorted(set(payload) - set(_QUALITY_FIELDS)),
        "present_optional_fields": present_optional,
        "ground_truth_available": expected is not None,
        "semantic_disagreements": disagreements,
    }


def _looks_truncated(raw: str) -> bool:
    text = raw.strip()
    if not text:
        return True
    if text.count("{") > text.count("}") or text.count("[") > text.count("]"):
        return True
    return not text.endswith(("}", "```"))


def _benchmark_vision_call(gateway, request, *, timing, **kwargs):
    try:
        return gateway.complete_with_image(request, timing=timing, **kwargs)
    except Exception as exc:
        if isinstance(exc, LLMResponseError):
            timing.setdefault("parse_failure_category", "unexpected_response_structure")
        else:
            timing.setdefault("parse_failure_category", "transport_or_model_error")
        exc.vision_metrics = dict(timing)
        raise


def _parse_benchmark_response(raw, timing):
    from app.ai.garment_analysis.vision_diagnostics import response_diagnostics

    timing.update(response_diagnostics(raw, timing))
    try:
        return _parse_json_object(raw)
    except json.JSONDecodeError as exc:
        exc.vision_metrics = dict(timing)
        raise


def _run_vision_variant(
    *,
    name: str,
    image_bytes: bytes,
    prompt: str,
    max_output_tokens: int,
    baseline: dict[str, Any] | None,
) -> dict[str, object]:
    gateway = _gateway()
    timing: dict[str, object] = {}
    image_base64 = base64.b64encode(image_bytes).decode("ascii")
    started = time.perf_counter()
    raw = _benchmark_vision_call(
        gateway,
        _vision_experiment_request(prompt=prompt, max_output_tokens=max_output_tokens),
        image_base64=image_base64,
        model=settings.ollama_vision_model or settings.ollama_model,
        keep_alive=settings.ollama_keep_alive,
        timing=timing,
    )
    timing["max_output_tokens"] = max_output_tokens
    payload = _parse_benchmark_response(raw, timing)
    timing["image_bytes"] = len(image_bytes)
    timing["image_base64_chars"] = len(image_base64)
    timing["prompt_chars"] = len(prompt)
    timing["max_output_tokens"] = max_output_tokens
    normalized = _normalize_metrics(
        name, int((time.perf_counter() - started) * 1000), timing
    )
    normalized["diagnostics"] = dict(timing)
    normalized["truncated"] = timing.get("truncation_confirmed", False)
    normalized["quality"] = {
        **_quality_score(payload, baseline),
        **_semantic_comparison(payload, None),
    }
    normalized["payload"] = payload
    return normalized


def _run_production_token_variant(
    *,
    image_path: Path,
    image_bytes: bytes,
    max_output_tokens: int,
    repeat: int,
    order_index: int,
    expected: dict[str, Any] | None,
) -> dict[str, object]:
    gateway = _gateway()
    timing: dict[str, object] = {}
    image_base64 = base64.b64encode(image_bytes).decode("ascii")
    started = time.perf_counter()
    raw = _benchmark_vision_call(
        gateway,
        _production_vision_request(max_output_tokens=max_output_tokens),
        image_base64=image_base64,
        model=settings.ollama_vision_model or settings.ollama_model,
        keep_alive=settings.ollama_keep_alive,
        timing=timing,
    )
    timing["max_output_tokens"] = max_output_tokens
    payload = _parse_benchmark_response(raw, timing)
    timing["image_bytes"] = len(image_bytes)
    timing["image_base64_chars"] = len(image_base64)
    timing["prompt_chars"] = len(_ANALYSIS_PROMPT)
    timing["max_output_tokens"] = max_output_tokens
    normalized = _normalize_metrics(
        f"{image_path.name}:tokens_{max_output_tokens}:run_{repeat}",
        int((time.perf_counter() - started) * 1000),
        timing,
    )
    normalized["image"] = str(image_path)
    normalized["image_name"] = image_path.name
    normalized["variant"] = f"tokens_{max_output_tokens}"
    normalized["max_output_tokens"] = max_output_tokens
    normalized["repeat"] = repeat
    normalized["order_index"] = order_index
    normalized["cold_model_candidate"] = repeat == 1 and order_index == 0
    normalized["payload"] = payload
    normalized["quality"] = _semantic_comparison(payload, expected)
    normalized["diagnostics"] = dict(timing)
    normalized["truncated"] = timing.get("truncation_confirmed", False)
    return normalized


def _token_variant_order(
    repeat: int, variants: tuple[int, ...] = _TOKEN_VALIDATION_VARIANTS
) -> tuple[int, ...]:
    offset = (repeat - 1) % len(variants)
    return variants[offset:] + variants[:offset]


def _vision_token_validation_summary(
    results: list[dict[str, object]],
) -> dict[str, object]:
    base = _summary(results)
    tasks = _flatten_task_results(results)
    by_variant: dict[str, dict[str, object]] = {}
    for task in tasks:
        variant = str(task.get("variant") or task.get("case"))
        bucket = by_variant.setdefault(
            variant,
            {
                "runs": 0,
                "successes": 0,
                "json_failures": 0,
                "truncations": 0,
                "timeouts": 0,
                "wall_ms": [],
                "prompt_eval_ms": [],
                "eval_ms": [],
                "eval_count": [],
                "missing_required_count": 0,
                "semantic_disagreement_count": 0,
            },
        )
        bucket["runs"] = int(bucket["runs"]) + 1
        for key in ("wall_ms", "prompt_eval_ms", "eval_ms", "eval_count"):
            value = task.get(key)
            if isinstance(value, (int, float)):
                bucket[key].append(value)
        if task.get("truncated"):
            bucket["truncations"] = int(bucket["truncations"]) + 1
        if task.get("ok"):
            bucket["successes"] = int(bucket["successes"]) + 1
            quality = task.get("quality")
            if isinstance(quality, dict):
                missing = quality.get("missing_required")
                disagreements = quality.get("semantic_disagreements")
                if isinstance(missing, list):
                    bucket["missing_required_count"] = int(
                        bucket["missing_required_count"]
                    ) + len(missing)
                if isinstance(disagreements, list):
                    bucket["semantic_disagreement_count"] = int(
                        bucket["semantic_disagreement_count"]
                    ) + len(disagreements)
        else:
            if task.get("timeout_type"):
                bucket["timeouts"] = int(bucket["timeouts"]) + 1
            elif task.get("exception_type") == "JSONDecodeError":
                bucket["json_failures"] = int(bucket["json_failures"]) + 1
    for bucket in by_variant.values():
        for key in ("wall_ms", "prompt_eval_ms", "eval_ms", "eval_count"):
            values = bucket.pop(key)
            if isinstance(values, list) and values:
                bucket[f"{key}_avg"] = round(sum(values) / len(values), 2)
                bucket[f"{key}_min"] = min(values)
                bucket[f"{key}_max"] = max(values)
            else:
                bucket[f"{key}_avg"] = None
                bucket[f"{key}_min"] = None
                bucket[f"{key}_max"] = None
        runs = int(bucket["runs"])
        bucket["timeout_rate"] = int(bucket["timeouts"]) / runs if runs else None
        bucket["json_failure_rate"] = (
            int(bucket["json_failures"]) / runs if runs else None
        )
        bucket["truncation_rate"] = int(bucket["truncations"]) / runs if runs else None
    base["by_variant"] = by_variant
    return base


def run_vision_token_validation(
    *,
    image_paths: list[Path],
    repeats: int,
    ground_truth_path: Path | None = None,
) -> dict[str, Any]:
    if not image_paths:
        raise SystemExit(
            "--garment-images is required for production-safe token validation."
        )
    ground_truth = _load_ground_truth(ground_truth_path)
    results: list[dict[str, object]] = []
    for image_path in image_paths:
        if not image_path.is_file():
            raise SystemExit(f"Image does not exist: {image_path}")
        preprocessing: dict[str, object] = {}
        normalized = normalize_garment_images(
            image_path.read_bytes(),
            filename=image_path.name,
            timing=preprocessing,
        )
        if not normalized.vision_ready:
            results.append(
                {
                    "case": f"{image_path.name}:preprocess",
                    "image": str(image_path),
                    "ok": False,
                    "exception_type": "ImagePreprocessError",
                    "error": f"Image is not vision-ready; detected_format={normalized.detected_format}",
                    "timeout_type": None,
                    "wall_ms": preprocessing.get("preprocess_ms"),
                    "preprocessing": preprocessing,
                }
            )
            continue
        expected = _ground_truth_for(image_path, ground_truth)
        for repeat in range(1, max(1, repeats) + 1):
            for order_index, token_budget in enumerate(_token_variant_order(repeat)):
                task_name = f"{image_path.name}:tokens_{token_budget}:run_{repeat}"
                result = _run_task(
                    task_name,
                    lambda token_budget=token_budget, repeat=repeat, order_index=order_index, expected=expected, image_path=image_path, normalized=normalized: _run_production_token_variant(
                        image_path=image_path,
                        image_bytes=bytes(normalized.vision),
                        max_output_tokens=token_budget,
                        repeat=repeat,
                        order_index=order_index,
                        expected=expected,
                    ),
                )
                result["variant"] = f"tokens_{token_budget}"
                result["max_output_tokens"] = token_budget
                result["preprocessing"] = preprocessing
                results.append(result)
    return {"summary": _vision_token_validation_summary(results), "results": results}


def run_vision_experiments(image_path: Path | None = None) -> dict[str, Any]:
    original = _image_bytes(image_path)
    variants = [
        ("current", original, _ANALYSIS_PROMPT, 256),
        ("downscale_640", _resize_jpeg(original, edge=640), _ANALYSIS_PROMPT, 256),
        ("compact_prompt", original, _COMPACT_VISION_PROMPT, 256),
        ("reduced_tokens_160", original, _ANALYSIS_PROMPT, 160),
        (
            "downscale_640_compact_prompt_tokens_160",
            _resize_jpeg(original, edge=640),
            _COMPACT_VISION_PROMPT,
            160,
        ),
        (
            "downscale_512_compact_prompt_tokens_128",
            _resize_jpeg(original, edge=512),
            _COMPACT_VISION_PROMPT,
            128,
        ),
    ]
    results: list[dict[str, object]] = []
    baseline: dict[str, Any] | None = None
    for name, image_bytes, prompt, max_output_tokens in variants:
        result = _run_task(
            name,
            lambda image_bytes=image_bytes, prompt=prompt, max_output_tokens=max_output_tokens, name=name, baseline=baseline: _run_vision_variant(
                name=name,
                image_bytes=image_bytes,
                prompt=prompt,
                max_output_tokens=max_output_tokens,
                baseline=baseline,
            ),
        )
        if (
            name == "current"
            and result.get("ok")
            and isinstance(result.get("payload"), dict)
        ):
            baseline = result["payload"]
            result["quality"] = {
                **_quality_score(baseline, baseline),
                **_semantic_comparison(baseline, None),
            }
        results.append(result)
    successful = [
        r for r in results if r.get("ok") and isinstance(r.get("payload"), dict)
    ]
    comparisons = [
        {
            "left": left["case"],
            "right": right["case"],
            "changed_fields": _quality_score(right["payload"], left["payload"])[
                "changed_vs_baseline"
            ],
        }
        for index, left in enumerate(successful)
        for right in successful[index + 1 :]
    ]
    return {
        "summary": _summary(results),
        "results": results,
        "baseline_comparison_available": baseline is not None,
        "successful_variant_comparisons": comparisons,
    }


def run_style_qa_repeated(*, runs: int) -> dict[str, Any]:
    results = [
        _run_task(f"style_qa_run_{index + 1}", _run_style_qa)
        for index in range(max(1, runs))
    ]
    return {"summary": _summary(results), "results": results}


def _run_outfit_selection() -> dict[str, object]:
    gateway = _gateway()
    provider = OllamaFashionProvider(gateway, model=settings.ollama_model)
    item_ids = [
        UUID("11111111-1111-4111-8111-111111111101"),
        UUID("11111111-1111-4111-8111-111111111102"),
        UUID("11111111-1111-4111-8111-111111111103"),
        UUID("11111111-1111-4111-8111-111111111104"),
    ]
    request = FashionPlanRequest(
        user_intent="party outfit, no invented garments",
        response_language="en",
        candidate_items=[
            FashionCandidateItem(
                id=item_ids[0],
                category="dress",
                engine_bucket="dress",
                color="white",
                subtype="short dress",
            ),
            FashionCandidateItem(
                id=item_ids[1],
                category="outerwear",
                engine_bucket="outer",
                color="olive",
                subtype="knit sweater",
                material="wool",
                texture="knit",
            ),
            FashionCandidateItem(
                id=item_ids[2],
                category="shoes",
                engine_bucket="shoe",
                color="pink",
                subtype="heels",
            ),
            FashionCandidateItem(
                id=item_ids[3],
                category="shoes",
                engine_bucket="shoe",
                color="nude",
                subtype="loafers",
            ),
        ],
        candidate_outfit_ids=[
            [item_ids[0], item_ids[2]],
            [item_ids[0], item_ids[1], item_ids[2]],
            [item_ids[0], item_ids[3]],
        ],
    )
    started = time.perf_counter()
    provider.compose(request)
    return _normalize_metrics(
        "outfit_selection",
        int((time.perf_counter() - started) * 1000),
        gateway.last_call or {},
    )


def _metric(metrics: dict[str, object], *names: str) -> object:
    for name in names:
        if name in metrics:
            return metrics[name]
    return None


def _normalize_metrics(
    case: str, wall_ms: int, metrics: dict[str, object]
) -> dict[str, object]:
    return {
        "case": case,
        "wall_ms": wall_ms,
        "queue_wait_ms": _metric(metrics, "queue_wait_ms", "ollama_queue_wait_ms"),
        "request_wall_ms": _metric(metrics, "wall_clock_ms", "ollama_wall_ms"),
        "model_load_ms": _metric(metrics, "load_ms", "ollama_load_ms"),
        "prompt_eval_ms": _metric(metrics, "prompt_eval_ms", "ollama_prompt_eval_ms"),
        "eval_ms": _metric(metrics, "eval_ms", "ollama_eval_ms"),
        "total_elapsed_ms": _metric(metrics, "total_ms", "ollama_total_ms"),
        "prompt_eval_count": _metric(
            metrics, "prompt_eval_count", "ollama_prompt_eval_count"
        ),
        "eval_count": _metric(metrics, "eval_count", "ollama_eval_count"),
        "raw": metrics,
    }


def _timeout_type(exc: BaseException) -> str | None:
    if isinstance(exc, LLMTimeoutError):
        return "llm_timeout"
    if isinstance(exc, ProviderTimeoutError):
        return "provider_timeout"
    if isinstance(exc, httpx.ReadTimeout):
        return "http_read_timeout"
    if isinstance(exc, httpx.TimeoutException):
        return "http_timeout"
    cause = exc.__cause__
    if cause is not None and cause is not exc:
        return _timeout_type(cause)
    return None


def _run_task(name: str, task: TaskCallable) -> dict[str, object]:
    started = time.perf_counter()
    try:
        result = task()
    except (
        Exception
    ) as exc:  # noqa: BLE001 - benchmark must record individual failures.
        return {
            "case": name,
            "ok": False,
            "wall_ms": int((time.perf_counter() - started) * 1000),
            "exception_type": type(exc).__name__,
            "error": type(exc).__name__,
            "timeout_type": _timeout_type(exc),
            "queue_wait_ms": None,
            "request_wall_ms": None,
            "model_load_ms": None,
            "prompt_eval_ms": None,
            "eval_ms": None,
            "total_elapsed_ms": None,
            **_normalize_metrics(
                name,
                int((time.perf_counter() - started) * 1000),
                getattr(exc, "vision_metrics", {}),
            ),
            "diagnostics": getattr(exc, "vision_metrics", {}),
            "truncated": getattr(exc, "vision_metrics", {}).get(
                "truncation_confirmed", False
            ),
        }
    return {
        "ok": True,
        **result,
        "case": result.get("case") or name,
        "wall_ms": result.get("wall_ms", int((time.perf_counter() - started) * 1000)),
        "exception_type": None,
        "error": None,
        "timeout_type": None,
    }


def _concurrent(
    name: str, left: tuple[str, TaskCallable], right: tuple[str, TaskCallable]
) -> dict[str, object]:
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {
            pool.submit(_run_task, task_name, task): task_name
            for task_name, task in (left, right)
        }
        results = [future.result() for future in as_completed(futures)]
    results.sort(key=lambda result: str(result["case"]))
    return {
        "case": name,
        "ok": all(bool(result.get("ok")) for result in results),
        "wall_ms": int((time.perf_counter() - started) * 1000),
        "results": results,
    }


def _flatten_task_results(
    results: Iterable[dict[str, object]],
) -> list[dict[str, object]]:
    flattened: list[dict[str, object]] = []
    for result in results:
        children = result.get("results")
        if isinstance(children, list):
            flattened.extend(
                child for child in children if isinstance(child, dict) and "ok" in child
            )
        elif "ok" in result:
            flattened.append(result)
    return flattened


def _summary(results: list[dict[str, object]]) -> dict[str, object]:
    tasks = _flatten_task_results(results)
    failures = [task for task in tasks if not task.get("ok")]
    return {
        "ok": not failures,
        "scenario_count": len(results),
        "task_count": len(tasks),
        "success_count": len(tasks) - len(failures),
        "failure_count": len(failures),
        "timeout_count": sum(1 for task in failures if task.get("timeout_type")),
        "failed_cases": [
            {
                "case": task.get("case"),
                "exception_type": task.get("exception_type"),
                "timeout_type": task.get("timeout_type"),
            }
            for task in failures
        ],
    }


def run_benchmark() -> dict[str, Any]:
    results = [
        _run_task("vision", _run_vision),
        _run_task("style_qa", _run_style_qa),
        _run_task("outfit_selection", _run_outfit_selection),
        _concurrent(
            "vision_plus_style_qa", ("vision", _run_vision), ("style_qa", _run_style_qa)
        ),
        _concurrent(
            "vision_plus_outfit_selection",
            ("vision", _run_vision),
            ("outfit_selection", _run_outfit_selection),
        ),
    ]
    return {"summary": _summary(results), "results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--run", action="store_true", help="Actually run local Ollama benchmarks."
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Write structured benchmark results to this JSON file.",
    )
    parser.add_argument(
        "--vision-experiments",
        action="store_true",
        help="Run opt-in Vision preprocessing/prompt/token experiments.",
    )
    parser.add_argument(
        "--image",
        type=Path,
        help="Image fixture to use for Vision experiments. Defaults to a synthetic JPEG.",
    )
    parser.add_argument(
        "--garment-images",
        nargs="+",
        type=Path,
        help="Explicit local garment image paths for token validation.",
    )
    parser.add_argument(
        "--ground-truth",
        type=Path,
        help="Optional JSON object keyed by image filename/path with human-reviewed fields.",
    )
    parser.add_argument(
        "--token-validation-runs",
        type=int,
        default=0,
        help="Run production-prompt token validation for 256/192/160.",
    )
    parser.add_argument(
        "--style-qa-runs",
        type=int,
        default=0,
        help="Run repeated Style QA measurements instead of the full benchmark.",
    )
    args = parser.parse_args(argv)
    if not args.run:
        raise SystemExit("Refusing to run expensive local benchmark without --run.")

    if args.token_validation_runs:
        report = run_vision_token_validation(
            image_paths=args.garment_images or [],
            repeats=args.token_validation_runs,
            ground_truth_path=args.ground_truth,
        )
    elif args.vision_experiments:
        report = run_vision_experiments(args.image)
    elif args.style_qa_runs:
        report = run_style_qa_repeated(runs=args.style_qa_runs)
    else:
        report = run_benchmark()
    output = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    print(output)
    if args.json_out:
        args.json_out.write_text(output + "\n", encoding="utf-8")
    summary = report["summary"]
    print(
        "Benchmark summary: "
        f"{summary['success_count']}/{summary['task_count']} tasks succeeded, "
        f"{summary['failure_count']} failed, {summary['timeout_count']} timed out."
    )
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
