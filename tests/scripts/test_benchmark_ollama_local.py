"""Regression tests for the opt-in local Ollama benchmark harness."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from app.ai.gateway.exceptions import LLMTimeoutError


def _load_benchmark_module() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / "benchmark_ollama_local.py"
    spec = importlib.util.spec_from_file_location("benchmark_ollama_local_test", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


benchmark = _load_benchmark_module()


def test_successful_benchmark_task_records_success() -> None:
    result = benchmark._run_task("style_qa", lambda: {"case": "style_qa", "wall_ms": 7})

    assert result["ok"] is True
    assert result["case"] == "style_qa"
    assert result["wall_ms"] == 7
    assert result["exception_type"] is None


def test_timed_out_benchmark_task_records_failure() -> None:
    def fail() -> dict[str, object]:
        raise LLMTimeoutError()

    result = benchmark._run_task("style_qa", fail)

    assert result["ok"] is False
    assert result["case"] == "style_qa"
    assert result["exception_type"] == "LLMTimeoutError"
    assert result["timeout_type"] == "llm_timeout"
    assert result["queue_wait_ms"] is None


def test_concurrent_tasks_survive_one_failure() -> None:
    def ok() -> dict[str, object]:
        return {"case": "vision", "wall_ms": 3}

    def fail() -> dict[str, object]:
        raise LLMTimeoutError()

    result = benchmark._concurrent(
        "vision_plus_style_qa", ("vision", ok), ("style_qa", fail)
    )

    assert result["ok"] is False
    assert len(result["results"]) == 2
    assert [child["ok"] for child in result["results"]].count(False) == 1


def test_concurrent_tasks_record_both_failures() -> None:
    def fail() -> dict[str, object]:
        raise LLMTimeoutError()

    result = benchmark._concurrent(
        "vision_plus_style_qa", ("vision", fail), ("style_qa", fail)
    )

    assert result["ok"] is False
    assert len(result["results"]) == 2
    assert all(child["ok"] is False for child in result["results"])
    assert all(child["timeout_type"] == "llm_timeout" for child in result["results"])


def test_summary_counts_nested_concurrent_failures() -> None:
    results = [
        {"case": "vision", "ok": True},
        {
            "case": "vision_plus_style_qa",
            "ok": False,
            "results": [
                {"case": "vision", "ok": True},
                {
                    "case": "style_qa",
                    "ok": False,
                    "exception_type": "LLMTimeoutError",
                    "timeout_type": "llm_timeout",
                },
            ],
        },
    ]

    summary = benchmark._summary(results)

    assert summary == {
        "ok": False,
        "scenario_count": 2,
        "task_count": 3,
        "success_count": 2,
        "failure_count": 1,
        "timeout_count": 1,
        "failed_cases": [
            {
                "case": "style_qa",
                "exception_type": "LLMTimeoutError",
                "timeout_type": "llm_timeout",
            }
        ],
    }


def test_main_writes_json_and_exits_nonzero_when_task_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    report = {
        "summary": {
            "ok": False,
            "scenario_count": 1,
            "task_count": 1,
            "success_count": 0,
            "failure_count": 1,
            "timeout_count": 1,
            "failed_cases": [{"case": "style_qa"}],
        },
        "results": [{"case": "style_qa", "ok": False}],
    }
    monkeypatch.setattr(benchmark, "run_benchmark", lambda: report)
    json_out = tmp_path / "benchmark.json"

    exit_code = benchmark.main(["--run", "--json-out", str(json_out)])

    assert exit_code == 1
    assert '"failure_count": 1' in json_out.read_text(encoding="utf-8")


def test_token_variant_order_rotates_between_repeats() -> None:
    assert benchmark._token_variant_order(1) == (256, 192, 160)
    assert benchmark._token_variant_order(2) == (192, 160, 256)
    assert benchmark._token_variant_order(3) == (160, 256, 192)


def test_semantic_comparison_records_missing_and_ground_truth_disagreements() -> None:
    comparison = benchmark._semantic_comparison(
        {"scene": "single_garment", "bucket": "top", "color": "black"},
        {"bucket": "dress", "color": "black"},
    )

    assert comparison["json_valid"] is True
    assert "layer_role" in comparison["missing_required"]
    assert comparison["semantic_disagreements"] == [
        {"field": "bucket", "expected": "dress", "actual": "top"}
    ]


def test_vision_token_validation_summary_groups_by_variant() -> None:
    results = [
        {
            "case": "a.jpg:tokens_256:run_1",
            "variant": "tokens_256",
            "ok": True,
            "wall_ms": 100,
            "prompt_eval_ms": 70,
            "eval_ms": 20,
            "eval_count": 30,
            "truncated": False,
            "quality": {"missing_required": [], "semantic_disagreements": []},
        },
        {
            "case": "a.jpg:tokens_160:run_1",
            "variant": "tokens_160",
            "ok": False,
            "exception_type": "JSONDecodeError",
            "timeout_type": None,
        },
        {
            "case": "b.jpg:tokens_160:run_1",
            "variant": "tokens_160",
            "ok": True,
            "wall_ms": 80,
            "prompt_eval_ms": 50,
            "eval_ms": 15,
            "eval_count": 20,
            "truncated": True,
            "quality": {
                "missing_required": ["texture"],
                "semantic_disagreements": [{"field": "color"}],
            },
        },
    ]

    summary = benchmark._vision_token_validation_summary(results)

    assert summary["failure_count"] == 1
    assert summary["by_variant"]["tokens_256"]["wall_ms_avg"] == 100
    assert summary["by_variant"]["tokens_160"]["runs"] == 2
    assert summary["by_variant"]["tokens_160"]["json_failures"] == 1
    assert summary["by_variant"]["tokens_160"]["truncations"] == 1
    assert summary["by_variant"]["tokens_160"]["missing_required_count"] == 1


def test_token_validation_requires_explicit_images() -> None:
    with pytest.raises(SystemExit):
        benchmark.run_vision_token_validation(image_paths=[], repeats=1)


@pytest.mark.parametrize(
    "raw,category",
    [
        ("", "empty_content"),
        ('{"bucket":', "truncated_json"),
        ('{"bucket": nope}', "invalid_json"),
        ("[]", "unexpected_response_structure"),
        ("```json\n{}\n```", "markdown_wrapped_json"),
        ("Here: {}", "extra_prose"),
    ],
)
def test_response_diagnostics(raw, category):
    from app.ai.garment_analysis.vision_diagnostics import response_diagnostics

    result = response_diagnostics(raw)
    assert result["parse_failure_category"] == category
    assert result["raw_response_chars"] == len(raw)
    assert "redacted_raw_preview" not in result


def test_parse_failure_preserves_metrics():
    result = benchmark._run_task(
        "bad",
        lambda: benchmark._parse_benchmark_response(
            '{"bucket":', {"ollama_eval_count": 160, "ollama_done_reason": "length"}
        ),
    )
    assert not result["ok"]
    assert result["eval_count"] == 160
    assert result["truncated"]
    assert result["diagnostics"]["parse_failure_category"] == "truncated_json"


def test_failed_baseline_and_full_field_comparison():
    payload = {"bucket": "top", "sleeve": "long", "accents": ["red"]}
    assert benchmark._quality_score(payload, None)["changed_vs_baseline"] is None
    other = {"bucket": "dress", "sleeve": None, "accents": []}
    assert set(benchmark._quality_score(payload, other)["changed_vs_baseline"]) == {
        "bucket",
        "sleeve",
        "accents",
    }


def test_debug_preview_redacts_values(monkeypatch):
    from app.ai.garment_analysis.vision_diagnostics import response_diagnostics

    monkeypatch.setenv("ASSORTI_VISION_DEBUG", "1")
    result = response_diagnostics('{"secret": "personal information"}' * 100)
    assert len(result["redacted_raw_preview"]) <= 512
    assert "secret" not in result["redacted_raw_preview"]
    assert "personal" not in result["redacted_raw_preview"]


def test_experiment_failed_baseline_compares_successful_variants(monkeypatch):
    monkeypatch.setattr(benchmark, "_image_bytes", lambda path: b"x")
    monkeypatch.setattr(benchmark, "_resize_jpeg", lambda content, **kw: content)

    def variant(**kwargs):
        if kwargs["name"] == "current":
            raise ValueError("failed baseline")
        payload = {
            "bucket": "dress" if kwargs["max_output_tokens"] == 256 else "top",
            "sleeve": "long",
            "accents": [],
        }
        return {
            "case": kwargs["name"],
            "payload": payload,
            "quality": benchmark._quality_score(payload, kwargs["baseline"]),
        }

    monkeypatch.setattr(benchmark, "_run_vision_variant", variant)
    report = benchmark.run_vision_experiments()
    assert report["baseline_comparison_available"] is False
    assert report["summary"]["failure_count"] == 1
    assert report["summary"]["success_count"] == 5
    assert all(
        r["quality"]["changed_vs_baseline"] is None for r in report["results"][1:]
    )
    assert any(
        c["changed_fields"] == ["bucket"]
        for c in report["successful_variant_comparisons"]
    )


def test_unknown_value_is_distinct_from_missing_and_incorrect():
    result = benchmark._semantic_comparison(
        {"bucket": None, "color": "red"}, {"bucket": "dress", "color": "black"}
    )
    assert "bucket" not in result["missing_required"]
    assert "bucket" in result["uncertain_fields"]
    assert result["semantic_disagreements"] == [
        {"field": "color", "expected": "black", "actual": "red"}
    ]


def test_semantic_consistency_flags_contract_contradictions():
    result = benchmark._semantic_comparison(
        {
            "bucket": "top",
            "subtype": "mini_dress",
            "pattern": "solid",
            "pattern_scale": "medium",
            "conf": 0.98,
            "Cues": "unexpected",
        },
        None,
    )
    assert "top_bucket_with_dress_subtype" in result["consistency_issues"]
    assert "solid_pattern_has_scale" in result["consistency_issues"]
    assert "confidence_must_be_per_field_object" in result["consistency_issues"]
    assert result["unexpected_fields"] == ["Cues"]


def test_compact_metadata_is_json_valid_but_not_contract_valid():
    result = benchmark._semantic_comparison(
        {
            "scene": "product photography",
            "bucket": "dress",
            "subtype": "sleeveless",
            "layer_role": "top",
            "sleeve": "none",
            "length": "short",
            "neckline": "round",
            "material": "fabric",
            "accents": "beaded waistband",
        },
        None,
    )
    assert result["json_valid"]
    assert {
        "scene",
        "subtype",
        "layer_role",
        "sleeve",
        "length",
        "neckline",
        "material",
        "accents",
    } <= set(result["invalid_value_fields"])


def test_incomplete_completion_is_distinct_from_token_limit():
    from app.ai.garment_analysis.vision_diagnostics import response_diagnostics

    result = response_diagnostics("{", {"ollama_done": False})
    assert result["completion_incomplete"]
    assert not result["truncation_confirmed"]
    assert result["parse_failure_category"] == "truncated_json"
