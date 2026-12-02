"""Report batch-upload detection against the owner's private photo set.

Photos stay outside git. Point BATCH_UPLOAD_TEST_DIR at the folder
(default ~/Development/assorti-private-assets/batch-test/). Each photo may have
a sidecar JSON file of the same name plus .json, for example coat.jpg.json,
with {"count": 3} as the ground-truth item count.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from app.ai.batch_upload.pipeline import BatchPipeline
from app.ai.batch_upload.stages import (
    AnalyzerTagger,
    FlatBackgroundSegmenter,
    MaskBackgroundRemover,
    OllamaGarmentDetector,
)
from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.ai.providers.factory import build_vision_provider
from app.config.settings import settings
from app.core.dependencies import get_ollama_gateway


def main() -> None:
    directory = Path(
        os.environ.get(
            "BATCH_UPLOAD_TEST_DIR",
            Path.home() / "Development" / "assorti-private-assets" / "batch-test",
        )
    )
    photos = sorted(
        path
        for path in directory.glob("*")
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
    )
    if not photos:
        print(f"No photos in {directory}")
        return
    gateway = get_ollama_gateway()
    pipeline = BatchPipeline(
        OllamaGarmentDetector(base_url=settings.ollama_base_url, model=settings.ollama_vision_model),
        FlatBackgroundSegmenter(),
        MaskBackgroundRemover(),
        AnalyzerTagger(
            GarmentAnalyzer(
                llm_gateway=gateway,
                vision_model=settings.ollama_vision_model or None,
                vision_provider=build_vision_provider(settings, gateway),
            )
        ),
        stage_timeout_seconds=90,
    )
    present = detected = correct = missed = false_positives = 0
    print(f"{'photo':<28} {'present':>7} {'detected':>8} {'correct':>7} {'missed':>6} {'false+':>6} {'sec':>6}")
    for photo in photos:
        sidecar = photo.with_name(photo.name + ".json")
        truth = 0
        if sidecar.is_file():
            truth = int(json.loads(sidecar.read_text()).get("count") or 0)
        started = time.perf_counter()
        result = pipeline.run(photo.read_bytes())
        elapsed = time.perf_counter() - started
        found = 0 if result.failure else len(result.items)
        matched = min(found, truth)
        missed_count = max(truth - found, 0)
        extra = max(found - truth, 0)
        present += truth
        detected += found
        correct += matched
        missed += missed_count
        false_positives += extra
        print(
            f"{photo.name[:28]:<28} {truth:7} {found:8} {matched:7} {missed_count:6} {extra:6} {elapsed:6.1f}"
        )
    print(
        f"{'TOTAL':<28} {present:7} {detected:8} {correct:7} {missed:6} {false_positives:6}"
    )


if __name__ == "__main__":
    main()
