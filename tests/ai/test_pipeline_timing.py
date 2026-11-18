"""Tests for Adèle pipeline stage timing."""

from uuid import uuid4

from app.ai.services.pipeline_timing import PipelineTimingTracker


def test_pipeline_timing_tracker_records_stages() -> None:
    conversation_id = uuid4()
    timing = PipelineTimingTracker(conversation_id)
    timing.mark("intent_detected")
    timing.mark("wardrobe_context_built")

    summary = timing.stage_summary()
    assert "intent_detected" in summary
    assert "wardrobe_context_built" in summary
    assert summary["wardrobe_context_built"] >= summary["intent_detected"]
    assert timing.total_ms >= 0
