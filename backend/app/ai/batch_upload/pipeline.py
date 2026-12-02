"""Detection → segmentation → background removal → tagging."""

from __future__ import annotations

import time
from collections.abc import Callable
from io import BytesIO

from PIL import Image

from app.ai.batch_upload.stages import FRIENDLY, crop_box, png_bytes, prepare_boxes, strip_metadata
from app.ai.batch_upload.types import (
    BackgroundRemover,
    Detector,
    PipelineItem,
    PipelineResult,
    Segmenter,
    Tagger,
)

ProgressCallback = Callable[[str, int, int, str], None]


class BatchPipeline:
    def __init__(
        self,
        detector: Detector,
        segmenter: Segmenter,
        remover: BackgroundRemover,
        tagger: Tagger,
        *,
        stage_timeout_seconds: float = 45.0,
    ) -> None:
        self._detector = detector
        self._segmenter = segmenter
        self._remover = remover
        self._tagger = tagger
        self._stage_timeout = stage_timeout_seconds

    def run(self, content: bytes, progress: ProgressCallback | None = None) -> PipelineResult:
        original = strip_metadata(content)
        image = Image.open(BytesIO(original)).convert("RGB")
        self._report(progress, "finding", 0, 0, "Finding items…")
        started = time.monotonic()
        try:
            detection = self._detector.detect(image)
        except Exception:
            return PipelineResult(
                failure="detection_failed",
                message=FRIENDLY["detection_failed"],
                original_png=original,
            )
        if detection.contains_person:
            return PipelineResult(
                failure="person_in_photo",
                message=FRIENDLY["person_in_photo"],
                original_png=original,
            )
        boxes = prepare_boxes(list(detection.items))
        if not boxes:
            return PipelineResult(
                failure="none_detected",
                message=FRIENDLY["none_detected"],
                original_png=original,
            )
        items: list[PipelineItem] = []
        total = len(boxes)
        for index, box in enumerate(boxes, start=1):
            if time.monotonic() - started > self._stage_timeout * (index + 1):
                break
            self._report(progress, "cleaning", index, total, f"{index} of {total} cleaned…")
            crop = crop_box(image, box)
            mask = self._segmenter.segment(crop)
            cleaned = self._remover.remove_background(crop, mask)
            self._report(progress, "tagging", index, total, f"Tagging {index} of {total}…")
            try:
                tags = self._tagger.tag(png_bytes(cleaned))
            except Exception:
                tags = {}
            items.append(
                PipelineItem(
                    box=box,
                    crop_png=png_bytes(crop),
                    mask_png=png_bytes(mask.convert("L")),
                    cleaned_png=png_bytes(cleaned),
                    tags=tags if isinstance(tags, dict) else {},
                )
            )
        if not items:
            return PipelineResult(
                failure="detection_failed",
                message=FRIENDLY["detection_failed"],
                original_png=original,
            )
        self._report(progress, "ready", total, total, f"Found {total} items")
        return PipelineResult(items=items, original_png=original)

    @staticmethod
    def _report(progress: ProgressCallback | None, stage: str, current: int, total: int, message: str) -> None:
        if progress is not None:
            progress(stage, current, total, message)
