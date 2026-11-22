#!/usr/bin/env python3
"""Diagnose garment vision classification end to end against the real local model.

For each synthetic fixture (tests/fixtures/garments/), prints:
  (a) the prompt sent to the vision model
  (b) the raw model JSON
  (c) the normalized GarmentFashionMetadata
  (d) what the web review form (GarmentAnalysisDialog) would pre-fill, including
      the client-side category-slug prediction bug in WardrobePage.handleConfirmAnalysis

Also compares normalized output against each fixture's ground truth
(tests/fixtures/garments/manifest.json) to flag model-quality limits (the local
2B model getting a visual judgment call wrong) separately from pipeline bugs
(a field never being requested/parsed/surfaced at all).

Usage: python scripts/diagnose_vision_classification.py [fixture_name ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, _ANALYSIS_PROMPT  # noqa: E402
from app.ai.gateway.ollama_gateway import build_ollama_gateway  # noqa: E402
from app.ai.styling.garment_vocab import category_slug_for  # noqa: E402
from app.config.settings import settings  # noqa: E402

FIXTURES_DIR = ROOT / "tests" / "fixtures" / "garments"


def simulate_review_form_prefill(metadata) -> dict[str, object]:
    dumped = metadata.model_dump(mode="json")
    predicted_slug = category_slug_for(dumped.get("engine_bucket"), dumped.get("subcategory"))
    return {
        "Garment category (bucket dropdown)": dumped.get("engine_bucket"),
        "Subtype": dumped.get("subcategory"),
        "Primary color": dumped.get("primary_color"),
        "Pattern": dumped.get("pattern"),
        "Material": dumped.get("material"),
        "Material confidence shown": dumped.get("field_confidence", {}).get("material"),
        "Fit": dumped.get("fit"),
        "Silhouette (not shown in current form)": dumped.get("silhouette"),
        "Length": dumped.get("length"),
        "Secondary colors": dumped.get("secondary_colors"),
        "Suitable seasons": dumped.get("suitable_seasons"),
        "Occasions": dumped.get("occasions"),
        "Style": [entry["value"] for entry in dumped.get("style_profiles", [])],
        "Formality score": dumped.get("formality_score"),
        "stray metadata.category (no longer used anywhere; kept only for a legacy auto-naming fallback)": dumped.get("category"),
        "Predicted wardrobe category slug (category_slug_for)": predicted_slug,
    }


def main() -> None:
    requested = sys.argv[1:]
    fixtures = sorted(FIXTURES_DIR.glob("*.jpg"))
    if requested:
        fixtures = [path for path in fixtures if path.stem in requested]
    manifest = json.loads((FIXTURES_DIR / "manifest.json").read_text())

    gateway = build_ollama_gateway(
        base_url=settings.ollama_base_url,
        model=settings.ollama_vision_model,
        timeout_seconds=120,
        num_ctx=settings.vision_num_ctx,
    )
    analyzer = GarmentAnalyzer(llm_gateway=gateway, vision_model=settings.ollama_vision_model)

    print("=" * 100)
    print("(a) PROMPT SENT TO THE VISION MODEL")
    print("=" * 100)
    print(_ANALYSIS_PROMPT)

    for path in fixtures:
        ground_truth = manifest.get(path.stem, {})
        print("\n" + "=" * 100)
        print(f"FIXTURE: {path.stem}  ({ground_truth.get('description', '?')})")
        print("=" * 100)

        image_bytes = path.read_bytes()
        timing: dict[str, object] = {}
        metadata = analyzer.analyze_image_bytes(image_bytes, timing=timing)

        print("\n(b) RAW MODEL JSON")
        print(json.dumps(metadata.vision_raw, indent=2, sort_keys=True))

        print("\n(c) NORMALIZED fashion_metadata (non-null fields)")
        dumped = metadata.model_dump(mode="json")
        for key, value in dumped.items():
            if value not in (None, [], {}, False) and key not in {"vision_raw", "initial_prediction"}:
                print(f"  {key}: {value}")

        print("\n(d) WHAT THE REVIEW FORM WOULD PRE-FILL")
        for label, value in simulate_review_form_prefill(metadata).items():
            print(f"  {label}: {value}")

        print("\nGROUND TRUTH vs NORMALIZED")
        predicted_slug = category_slug_for(dumped.get("engine_bucket"), dumped.get("subcategory"))
        for key, expected in ground_truth.items():
            if not key.startswith("expected_"):
                continue
            field = key.removeprefix("expected_")
            actual = predicted_slug if field == "category_slug" else dumped.get(field)
            match = "OK" if actual == expected else "MISMATCH"
            print(f"  [{match}] {field}: expected={expected!r} actual={actual!r}")


if __name__ == "__main__":
    main()
