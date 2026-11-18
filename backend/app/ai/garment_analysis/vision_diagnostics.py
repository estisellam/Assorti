"""Content-free Vision diagnostics; never retain images or model values."""

import json
import logging
import os
import re

logger = logging.getLogger(__name__)


def response_diagnostics(raw, timing=None):
    timing = timing or {}
    text = raw.strip() if isinstance(raw, str) else ""
    category = None
    if not isinstance(raw, str):
        category = "unexpected_response_structure"
    elif not text:
        category = "empty_content"
    else:
        try:
            value = json.loads(text)
            if not isinstance(value, dict):
                category = "unexpected_response_structure"
        except json.JSONDecodeError as exc:
            if text.startswith("```"):
                category = "markdown_wrapped_json"
            elif not text.startswith("{") or exc.msg == "Extra data":
                category = "extra_prose"
            elif (
                timing.get("ollama_done_reason") == "length"
                or exc.msg.startswith("Unterminated")
                or exc.pos >= len(text) - 1
            ):
                category = "truncated_json"
            else:
                category = "invalid_json"
    result = {
        "raw_response_chars": len(raw) if isinstance(raw, str) else None,
        "parse_failure_category": category,
        "truncation_confirmed": timing.get("ollama_done_reason") == "length",
        "completion_incomplete": timing.get("ollama_done") is False,
    }
    if os.environ.get("ASSORTI_VISION_DEBUG") == "1":
        # Bounded syntax-only view: redact ALL words, numbers and string values.
        result["redacted_raw_preview"] = re.sub(r"[^{}\[\]:,\s]", "x", text[:512])
    return result


def log_response(raw, timing=None):
    result = response_diagnostics(raw, timing)
    logger.info("vision_response_diagnostics %s", result)
    return result


def failure_diagnostics(exc, diagnostics):
    """Never retain exception messages, headers, URLs, bodies or model values."""
    import asyncio
    import httpx
    from app.ai.gateway.exceptions import LLMCancelledError, LLMLockTimeoutError

    cause = exc
    seen = set()
    while cause.__cause__ is not None and id(cause) not in seen:
        seen.add(id(cause))
        # Preserve HTTPX classification, rather than losing it to httpcore/socket.
        if isinstance(cause, httpx.HTTPError):
            break
        cause = cause.__cause__
    result = {"exception_type": type(cause).__name__}
    if isinstance(exc, LLMLockTimeoutError):
        result.update(failure_category="lock_timeout", timeout_stage="lock_wait")
    elif isinstance(cause, httpx.TimeoutException):
        result["failure_category"] = "timeout"
        result["timeout_stage"] = next((stage for cls, stage in (
            (httpx.ConnectTimeout, "connect"), (httpx.ReadTimeout, "read"),
            (httpx.WriteTimeout, "write"), (httpx.PoolTimeout, "pool")
        ) if isinstance(cause, cls)), "unknown")
    elif isinstance(exc, (LLMCancelledError, asyncio.CancelledError, KeyboardInterrupt)):
        result["failure_category"] = "cancellation"
    elif isinstance(cause, httpx.HTTPStatusError):
        result["failure_category"] = "upstream_http_error"
        result["upstream_http_status"] = cause.response.status_code
    elif isinstance(cause, httpx.HTTPError):
        result["failure_category"] = "transport_failure"
    else:
        result["failure_category"] = diagnostics.get("failure_category") or diagnostics.get("parse_failure_category") or "unexpected_response_structure"
    return result


def classify_output(raw, timing):
    """Strict raw contract checks for QA only; production normalization is unchanged."""
    result = response_diagnostics(raw, timing)
    if result["completion_incomplete"] or result["truncation_confirmed"]:
        result["failure_category"] = "incomplete_generation"
    elif result["parse_failure_category"]:
        result["failure_category"] = "json_parsing_failure"
    else:
        # Return counts only: never persist arbitrary keys, values or disagreements.
        from scripts.benchmark_ollama_local import _semantic_comparison
        payload = json.loads(raw)
        quality = _semantic_comparison(payload, None)
        from app.ai.styling import garment_vocab as vocab
        extra_invalid = sum(
            payload_value is not None and (not isinstance(payload_value, str) or payload_value not in allowed)
            for payload_value, allowed in ((payload.get("color"), vocab.COLORS),
                                           (payload.get("texture"), vocab.TEXTURES))
        )
        confidence = payload.get("conf")
        if confidence is not None and not isinstance(confidence, dict):
            extra_invalid += 1
        result["missing_required_count"] = len(quality["missing_required"])
        result["invalid_value_count"] = len(quality["invalid_value_fields"]) + extra_invalid
        result["consistency_issue_count"] = len(quality["consistency_issues"])
        result["uncertain_field_count"] = len(quality["uncertain_fields"])
        result["ground_truth_available"] = False
        result["failure_category"] = (
            "schema_failure" if result["missing_required_count"] or result["invalid_value_count"]
            else "semantic_validation_failure" if result["consistency_issue_count"] else None
        )
    return result


def safe_envelope_diagnostics(body):
    """Allowlist error families and completion scalars; never copy upstream text."""
    if not isinstance(body, dict):
        return {"upstream_error_body_json": True}
    error = body.get("error")
    code = None
    if error:
        code = "unclassified_model_error"
        if isinstance(error, str):
            message = error[:1024].lower()
            for needles, category in (
                (("not found", "pull model"), "model_unavailable"),
                (("does not support images", "does not support vision"), "vision_unsupported"),
                (("out of memory", "insufficient memory"), "resource_exhaustion"),
                (("failed to load", "unable to load"), "model_load_failure"),
            ):
                if any(needle in message for needle in needles):
                    code = category
                    break
    result = {"upstream_error_body_json": True, "upstream_error_code": code,
              "ollama_done": body.get("done") if type(body.get("done")) is bool else None,
              "ollama_done_reason": body.get("done_reason") if body.get("done_reason") in ("stop", "length", "load", "unload") else None}
    for field in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration", "prompt_eval_count", "eval_count"):
        value = body.get(field)
        if type(value) in (int, float) and value >= 0 and value < 1e18:
            result["ollama_" + field] = value
    return result
