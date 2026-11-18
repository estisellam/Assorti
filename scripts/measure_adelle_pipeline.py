#!/usr/bin/env python3
"""Run real Adèle scenarios and capture adelle_pipeline_timing extras."""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.cache.wardrobe_version import WardrobeVersionService  # noqa: E402
from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine  # noqa: E402
from app.ai.fashion_reasoning.agent import AdeleFashionReasoningAgent  # noqa: E402
from app.ai.gateway.ollama_gateway import build_ollama_gateway  # noqa: E402
from app.ai.intelligence.engine import FashionIntelligenceEngine  # noqa: E402
from app.ai.prompts.examples.library import FewShotExampleSelector  # noqa: E402
from app.ai.prompts.registry import PromptRegistry  # noqa: E402
from app.ai.rag.document_ingester import KnowledgeDocumentIngester  # noqa: E402
from app.ai.rag.embedding_service import build_ollama_embedding_service  # noqa: E402
from app.ai.rag.retriever import KnowledgeRetriever  # noqa: E402
from app.ai.rag.vector_store import LocalVectorStore  # noqa: E402
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine  # noqa: E402
from app.ai.schemas.intent import AdelleIntent  # noqa: E402
from app.ai.schemas.message import MessageCreateRequest  # noqa: E402
from app.ai.services.adelle_service import AdelleService, AdelleServiceConfig  # noqa: E402
from app.ai.services.intent_detector import RuleBasedIntentDetector  # noqa: E402
from app.ai.services.learned_preferences_provider import (  # noqa: E402
    PlaceholderLearnedPreferencesProvider,
)
from app.ai.services.prompt_builder import PromptBuilder  # noqa: E402
from app.ai.services.response_enricher import ResponseEnricher  # noqa: E402
from app.ai.services.response_validator import ResponseValidator  # noqa: E402
from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder  # noqa: E402
from app.ai.style_knowledge.provider import StyleKnowledgeProvider  # noqa: E402
from app.ai.wardrobe_index.cache import WardrobeIndexCache  # noqa: E402
from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider  # noqa: E402
from app.config.settings import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.database import Base  # noqa: E402
from app.models.category import Category  # noqa: E402
import app.models  # noqa: E402, F401
from app.repositories.clothing_item_repository import ClothingItemRepository  # noqa: E402
from app.repositories.conversation_repository import ConversationRepository  # noqa: E402
from app.repositories.outfit_repository import OutfitRepository  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402

OUTPUT_DIR = ROOT / "scripts" / "benchmark_output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class TimingCaptureHandler(logging.Handler):
    """Capture pipeline, token, and Ollama timing LogRecord extras."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.events: list[dict[str, Any]] = []
        self.token_events: list[dict[str, Any]] = []
        self.ollama_events: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if message == "adelle_pipeline_timing":
            payload: dict[str, Any] = {
                "msg": message,
                "created": record.created,
            }
            for key, value in record.__dict__.items():
                if key.startswith("stage_") or key in {
                    "conversation_id",
                    "total_ms",
                    "intent",
                    "intent_source",
                }:
                    payload[key] = value
            self.events.append(payload)
            return

        if message == "adelle_prompt_tokens":
            self.token_events.append(
                {
                    key: getattr(record, key)
                    for key in (
                        "conversation_id",
                        "intent",
                        "compact_mode",
                        "attempt",
                        "system_prompt_tokens",
                        "wardrobe_context_tokens",
                        "conversation_history_tokens",
                        "rag_tokens",
                        "fashion_reasoning_tokens",
                        "user_message_tokens",
                        "few_shot_tokens",
                        "stylist_brief_tokens",
                        "total_input_tokens",
                        "output_tokens",
                        "estimator",
                    )
                    if hasattr(record, key)
                }
            )
            return

        if message.startswith("ollama_gateway_timing"):
            parts = message.split()
            parsed: dict[str, Any] = {"msg": "ollama_gateway_timing", "created": record.created}
            for part in parts[1:]:
                if "=" not in part:
                    continue
                key, raw = part.split("=", 1)
                if raw in {"None", "none"}:
                    parsed[key] = None
                else:
                    try:
                        parsed[key] = int(raw)
                    except ValueError:
                        parsed[key] = raw
            self.ollama_events.append(parsed)


@dataclass
class ScenarioResult:
    name: str
    content: str
    client_elapsed_ms: int
    status: str
    intent: str | None
    intent_source: str | None
    assistant_preview: str
    timing: dict[str, Any]
    stage_deltas: dict[str, int]
    mapped: dict[str, int | None]
    prompt_tokens: dict[str, Any]
    ollama_timings: list[dict[str, Any]]
    ollama_totals: dict[str, int | None]


def _seed_categories(session: Session) -> dict[str, UUID]:
    specs = [
        ("Tops", "tops"),
        ("Bottoms", "bottoms"),
        ("Dresses", "dresses"),
        ("Shoes", "shoes"),
        ("Outerwear", "outerwear"),
        ("Accessories", "accessories"),
    ]
    mapping: dict[str, UUID] = {}
    for index, (name, slug) in enumerate(specs, start=1):
        category_id = UUID(f"aaaaaaaa-aaaa-4aaa-8aaa-{index:012d}")
        session.add(
            Category(
                id=category_id,
                name=name,
                slug=slug,
                sort_order=index,
                is_system=True,
            )
        )
        mapping[slug] = category_id
    session.commit()
    return mapping


def _seed_wardrobe(session: Session, user_id: UUID, categories: dict[str, UUID]) -> None:
    clothing = ClothingItemRepository(session)
    items = [
        ("tops", "White Cotton Shirt", "white", "All", "Casual"),
        ("tops", "Navy Silk Blouse", "navy", "All", "Work"),
        ("tops", "Pink Knit Sweater", "pink", "Winter", "Casual"),
        ("tops", "Black Turtleneck", "black", "Winter", "Evening"),
        ("bottoms", "Beige Tailored Trousers", "beige", "All", "Work"),
        ("bottoms", "Black Cigarette Pants", "black", "All", "Evening"),
        ("bottoms", "Light Denim Jeans", "blue", "Summer", "Casual"),
        ("bottoms", "Cream Midi Skirt", "cream", "Spring", "Casual"),
        ("dresses", "Champagne Cocktail Dress", "beige", "Summer", "Wedding"),
        ("dresses", "Black Evening Gown", "black", "All", "Formal"),
        ("dresses", "Floral Summer Dress", "multicolor", "Summer", "Casual"),
        ("shoes", "Black Leather Heels", "black", "All", "Evening"),
        ("shoes", "Nude Court Heels", "beige", "All", "Wedding"),
        ("shoes", "White Sneakers", "white", "Summer", "Casual"),
        ("shoes", "Brown Loafers", "brown", "All", "Work"),
        ("outerwear", "Camel Wool Coat", "camel", "Winter", "Casual"),
        ("outerwear", "Navy Blazer", "navy", "All", "Work"),
        ("accessories", "Gold Hoop Earrings", "gold", "All", "Evening"),
        ("accessories", "Structured Black Tote", "black", "All", "Work"),
    ]
    for category_slug, name, color, season, occasion in items:
        clothing.create(
            user_id,
            {
                "category_id": categories[category_slug],
                "name": name,
                "color": color,
                "season": season,
                "occasion": occasion,
                "is_favorite": False,
                "tags": [],
            },
        )


def _build_service(session: Session) -> AdelleService:
    style_provider = StyleKnowledgeProvider()
    clothing_repo = ClothingItemRepository(session)
    outfit_repo = OutfitRepository(session)
    embedding = build_ollama_embedding_service(
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    vector_path = OUTPUT_DIR / f"rag_vectors_{uuid.uuid4().hex[:8]}.json"
    vector_store = LocalVectorStore(storage_path=vector_path)
    ingester = KnowledgeDocumentIngester(
        style_knowledge_provider=style_provider,
        embedding_service=embedding,
        vector_store=vector_store,
    )
    retriever = KnowledgeRetriever(
        embedding_service=embedding,
        vector_store=vector_store,
        document_ingester=ingester,
        default_top_k=settings.rag_top_k,
    )
    llm = build_ollama_gateway(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
        num_ctx=settings.ollama_num_ctx,
    )
    wardrobe_version = WardrobeVersionService(
        clothing_item_repository=clothing_repo,
        outfit_repository=outfit_repo,
    )
    wardrobe_provider = CachedOutfitWardrobeProvider(
        clothing_item_repository=clothing_repo,
        wardrobe_version_service=wardrobe_version,
        wardrobe_index_cache=WardrobeIndexCache(),
    )
    return AdelleService(
        conversation_repository=ConversationRepository(session),
        intent_detector=RuleBasedIntentDetector(),
        wardrobe_context_builder=WardrobeContextBuilder(
            user_repository=UserRepository(session),
            clothing_item_repository=clothing_repo,
            outfit_repository=outfit_repo,
            conversation_repository=ConversationRepository(session),
            style_knowledge_provider=style_provider,
            learned_preferences_provider=PlaceholderLearnedPreferencesProvider(),
            wardrobe_version_service=wardrobe_version,
        ),
        knowledge_retriever=retriever,
        prompt_builder=PromptBuilder(PromptRegistry()),
        response_validator=ResponseValidator(),
        response_enricher=ResponseEnricher(),
        llm_gateway=llm,
        prompt_registry=PromptRegistry(),
        fashion_intelligence_engine=FashionIntelligenceEngine(style_provider),
        outfit_candidate_engine=RuleBasedOutfitCandidateEngine(),
        fashion_reasoning_agent=AdeleFashionReasoningAgent(llm_gateway=llm),
        outfit_fashion_intelligence_engine=OutfitFashionIntelligenceEngine(),
        outfit_wardrobe_provider=wardrobe_provider,
        few_shot_selector=FewShotExampleSelector(),
        config=AdelleServiceConfig(
            temperature=settings.adelle_temperature,
            max_conversation_messages=settings.adelle_max_conversation_messages,
            model_name=settings.ollama_model,
            rag_top_k=settings.rag_top_k,
            rag_top_k_outfit=settings.rag_top_k_outfit,
            max_output_tokens=settings.adelle_max_output_tokens,
        ),
    )


def _extract_stage_deltas(timing: dict[str, Any]) -> dict[str, int]:
    deltas: dict[str, int] = {}
    index = 1
    while f"stage_{index}" in timing:
        name = str(timing[f"stage_{index}"])
        delta = int(timing.get(f"stage_{index}_delta_ms") or 0)
        deltas[name] = deltas.get(name, 0) + delta
        index += 1
    return deltas


def _map_stages(deltas: dict[str, int]) -> dict[str, int | None]:
    """Map raw stage marks into the report buckets requested by the user."""
    intent = deltas.get("intent_detected", 0)
    wardrobe = deltas.get("wardrobe_context_built", 0) + deltas.get(
        "outfit_refinement_context_rebuilt", 0
    )

    outfit_engine = sum(
        deltas.get(name, 0)
        for name in (
            "active_outfit_evaluated",
            "conversation_context_analyzed",
            "readiness_evaluated",
            "readiness_clarification_required",
            "style_profile_resolved",
            "stylist_brief_built",
            "outfit_candidates_evaluated",
            "outfit_selection_completed",
            "incomplete_outfit_recommendation",
            "insufficient_wardrobe",
        )
    )

    fashion_reasoning = 0
    for name, value in deltas.items():
        if name.startswith("fashion_reasoning") or name in {
            "fashion_intelligence_ranker_selected",
        }:
            fashion_reasoning += value
        if name.startswith("main_llm_attempt_") and name.endswith("_started"):
            # ignore start markers; completed captures wall time
            pass

    rag = deltas.get("rag_retrieved", 0)

    main_llm = deltas.get("prompt_built", 0) + deltas.get("response_enriched", 0)
    main_llm += deltas.get("main_llm_completed", 0)
    for name, value in deltas.items():
        if name.startswith("main_llm_attempt_") and name.endswith("_completed"):
            main_llm += value

    persistence = deltas.get("response_persisted", 0) + deltas.get("outfit_state_updated", 0)

    return {
        "intent_detection": intent,
        "wardrobe_context": wardrobe,
        "outfit_engine": outfit_engine,
        "fashion_reasoning": fashion_reasoning,
        "rag": rag,
        "main_llm": main_llm,
        "persistence": persistence,
        "total": None,
    }


def _sum_ollama(events: list[dict[str, Any]]) -> dict[str, int | None]:
    if not events:
        return {
            "prompt_eval_ms": None,
            "eval_ms": None,
            "total_ms": None,
            "calls": 0,
        }
    prompt_eval = sum(int(e["prompt_eval_ms"]) for e in events if e.get("prompt_eval_ms") is not None)
    eval_ms = sum(int(e["eval_ms"]) for e in events if e.get("eval_ms") is not None)
    total_ms = sum(int(e["total_ms"]) for e in events if e.get("total_ms") is not None)
    return {
        "prompt_eval_ms": prompt_eval,
        "eval_ms": eval_ms,
        "total_ms": total_ms,
        "calls": len(events),
    }


def _run_message(
    *,
    name: str,
    service: AdelleService,
    user: Any,
    conversation_id: UUID,
    content: str,
    explicit_intent: str | None,
    capture: TimingCaptureHandler,
    requested_occasion: str | None = None,
    requested_season: str | None = None,
) -> ScenarioResult:
    before = len(capture.events)
    before_tokens = len(capture.token_events)
    before_ollama = len(capture.ollama_events)
    payload = MessageCreateRequest(
        content=content,
        explicit_intent=AdelleIntent(explicit_intent) if explicit_intent else None,
        requested_occasion=requested_occasion,
        requested_season=requested_season,
    )
    started = time.perf_counter()
    try:
        response = service.send_message(user, conversation_id, payload)
        status = "ok"
        intent = response.intent.value
        intent_source = response.intent_source
        preview = response.assistant_message.content[:180]
    except Exception as exc:  # noqa: BLE001
        status = f"error:{type(exc).__name__}:{exc}"
        intent = None
        intent_source = None
        preview = ""
    client_elapsed_ms = int((time.perf_counter() - started) * 1000)
    timing = capture.events[before:][-1] if len(capture.events) > before else {}
    token_events = capture.token_events[before_tokens:]
    ollama_events = capture.ollama_events[before_ollama:]
    deltas = _extract_stage_deltas(timing)
    mapped = _map_stages(deltas)
    mapped["total"] = int(timing.get("total_ms") or client_elapsed_ms)
    return ScenarioResult(
        name=name,
        content=content,
        client_elapsed_ms=client_elapsed_ms,
        status=status,
        intent=intent or timing.get("intent"),
        intent_source=intent_source or timing.get("intent_source"),
        assistant_preview=preview,
        timing=timing,
        stage_deltas=deltas,
        mapped=mapped,
        prompt_tokens=token_events[-1] if token_events else {},
        ollama_timings=ollama_events,
        ollama_totals=_sum_ollama(ollama_events),
    )


def _new_conversation(session: Session, user_id: UUID, title: str) -> UUID:
    return ConversationRepository(session).create(user_id, title).id


def main() -> int:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()

    capture = TimingCaptureHandler()
    # Attach once on the root logger so child loggers propagate without duplication.
    logging.getLogger().addHandler(capture)
    for logger_name in (
        "app.ai.services.pipeline_timing",
        "app.ai.services.adelle_service",
        "app.ai.services.prompt_token_metrics",
        "app.ai.gateway.ollama_gateway",
    ):
        logging.getLogger(logger_name).setLevel(logging.INFO)

    print(f"Ollama model={settings.ollama_model} embed={settings.ollama_embedding_model}")
    categories = _seed_categories(session)
    user = UserRepository(session).create(
        email=f"bench-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("benchmark-password"),
        display_name="Benchmark User",
    )
    _seed_wardrobe(session, user.id, categories)
    service = _build_service(session)
    results: list[ScenarioResult] = []

    # Independent outfit scenarios each get a fresh conversation.
    independent = [
        ("casual", "Build me a casual weekend outfit.", "casual", None),
        ("business", "Create a polished black office outfit.", "work", None),
        ("wedding", "Build me an elegant wedding guest outfit.", "wedding", None),
        ("creative", "Build a very bold and colorful look.", "evening", None),
        ("surprise_me", "Surprise me with an outfit from my wardrobe.", "casual", None),
        ("seasonal_outfit", "Build me a summer outfit for vacation.", "vacation", "summer"),
    ]
    for index, (name, content, occasion, season) in enumerate(independent, start=1):
        conversation_id = _new_conversation(session, user.id, name)
        print(f"\n[{index}/10] {name}: {content}")
        result = _run_message(
            name=name,
            service=service,
            user=user,
            conversation_id=conversation_id,
            content=content,
            explicit_intent=None,
            capture=capture,
            requested_occasion=occasion,
            requested_season=season,
        )
        results.append(result)
        print(
            f"  status={result.status} intent={result.intent} "
            f"total={result.mapped.get('total')}ms "
            f"engine={result.mapped.get('outfit_engine')} "
            f"rag={result.mapped.get('rag')} "
            f"llm={result.mapped.get('main_llm')} "
            f"tokens_in={result.prompt_tokens.get('total_input_tokens')} "
            f"ttft={result.ollama_totals.get('prompt_eval_ms')} "
            f"gen={result.ollama_totals.get('eval_ms')}"
        )
        print(f"  preview={result.assistant_preview!r}")

    # Follow-up modification: seed an outfit, then refine.
    follow_conv = _new_conversation(session, user.id, "follow_up")
    print("\n[seed] follow_up base outfit")
    _run_message(
        name="follow_up_seed",
        service=service,
        user=user,
        conversation_id=follow_conv,
        content="Build me a casual weekend outfit.",
        explicit_intent=None,
        capture=capture,
        requested_occasion="casual",
    )
    print("\n[7/10] follow_up_modification: Make it more elegant and refined.")
    results.append(
        _run_message(
            name="follow_up_modification",
            service=service,
            user=user,
            conversation_id=follow_conv,
            content="Make it more elegant and refined.",
            explicit_intent=None,
            capture=capture,
        )
    )
    print(
        f"  status={results[-1].status} intent={results[-1].intent} "
        f"total={results[-1].mapped.get('total')}ms "
        f"llm={results[-1].mapped.get('main_llm')}"
    )
    print(f"  preview={results[-1].assistant_preview!r}")

    # Different shoes: seed an outfit, then ask for different shoes.
    shoes_conv = _new_conversation(session, user.id, "different_shoes")
    print("\n[seed] different_shoes base outfit")
    _run_message(
        name="different_shoes_seed",
        service=service,
        user=user,
        conversation_id=shoes_conv,
        content="Build me a polished office outfit.",
        explicit_intent=None,
        capture=capture,
        requested_occasion="work",
    )
    print("\n[8/10] different_shoes: Show me different shoes for this look.")
    results.append(
        _run_message(
            name="different_shoes",
            service=service,
            user=user,
            conversation_id=shoes_conv,
            content="Show me different shoes for this look.",
            explicit_intent=None,
            capture=capture,
        )
    )
    print(
        f"  status={results[-1].status} intent={results[-1].intent} "
        f"total={results[-1].mapped.get('total')}ms "
        f"llm={results[-1].mapped.get('main_llm')}"
    )
    print(f"  preview={results[-1].assistant_preview!r}")

    # Analysis scenarios on a clean conversation.
    analysis_conv = _new_conversation(session, user.id, "analysis")
    print("\n[9/10] wardrobe_analysis: Analyze my wardrobe...")
    results.append(
        _run_message(
            name="wardrobe_analysis",
            service=service,
            user=user,
            conversation_id=analysis_conv,
            content="Analyze my wardrobe and highlight gaps or imbalances.",
            explicit_intent="wardrobe_analysis",
            capture=capture,
        )
    )
    print(
        f"  status={results[-1].status} intent={results[-1].intent} "
        f"total={results[-1].mapped.get('total')}ms"
    )
    print(f"  preview={results[-1].assistant_preview!r}")

    print("\n[10/10] color_advice: Help me understand which colors...")
    results.append(
        _run_message(
            name="color_advice",
            service=service,
            user=user,
            conversation_id=analysis_conv,
            content="Help me understand which colors work best with my wardrobe.",
            explicit_intent="style_question",
            capture=capture,
        )
    )
    print(
        f"  status={results[-1].status} intent={results[-1].intent} "
        f"total={results[-1].mapped.get('total')}ms"
    )
    print(f"  preview={results[-1].assistant_preview!r}")

    # Keep only the 10 named scenarios in the primary results list.
    named = {result.name for result in results}
    assert named >= {
        "casual",
        "business",
        "wedding",
        "creative",
        "surprise_me",
        "seasonal_outfit",
        "follow_up_modification",
        "different_shoes",
        "wardrobe_analysis",
        "color_advice",
    }

    llm_results = [
        result
        for result in results
        if (result.mapped.get("main_llm") or 0) > 0
        or (result.ollama_totals.get("calls") or 0) > 0
    ]
    summary: dict[str, Any] = {
        "scenario_count": len(results),
        "llm_scenario_count": len(llm_results),
        "avg_e2e_ms_all": (
            sum(int(r.mapped.get("total") or 0) for r in results) / len(results)
            if results
            else 0
        ),
        "avg_e2e_ms_llm": (
            sum(int(r.mapped.get("total") or 0) for r in llm_results) / len(llm_results)
            if llm_results
            else 0
        ),
        "avg_main_llm_ms": (
            sum(int(r.mapped.get("main_llm") or 0) for r in llm_results) / len(llm_results)
            if llm_results
            else 0
        ),
        "avg_input_tokens": (
            sum(int(r.prompt_tokens.get("total_input_tokens") or 0) for r in llm_results)
            / len(llm_results)
            if llm_results
            else 0
        ),
        "avg_first_token_ms": (
            sum(int(r.ollama_totals.get("prompt_eval_ms") or 0) for r in llm_results)
            / len(llm_results)
            if llm_results
            else 0
        ),
        "avg_generation_ms": (
            sum(int(r.ollama_totals.get("eval_ms") or 0) for r in llm_results)
            / len(llm_results)
            if llm_results
            else 0
        ),
    }
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": settings.ollama_model,
        "embedding_model": settings.ollama_embedding_model,
        "label": "after_prompt_compression",
        "summary": summary,
        "results": [asdict(result) for result in results],
        "raw_timing_events": capture.events,
        "raw_token_events": capture.token_events,
        "raw_ollama_events": capture.ollama_events,
    }
    out_path = OUTPUT_DIR / "adelle_pipeline_benchmark.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")
    print("Summary:", json.dumps(summary, indent=2))
    session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
