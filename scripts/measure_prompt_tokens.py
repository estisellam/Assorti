#!/usr/bin/env python3
"""Measure main LLM prompt token composition across real Adèle requests."""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from pathlib import Path
from statistics import mean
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

TOKEN_FIELDS = (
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
)


class TokenCaptureHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.events: list[dict[str, Any]] = []
        self.ollama_events: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if message == "adelle_prompt_tokens":
            payload = {
                key: getattr(record, key)
                for key in (
                    "conversation_id",
                    "intent",
                    "compact_mode",
                    "attempt",
                    *TOKEN_FIELDS,
                    "estimator",
                )
                if hasattr(record, key)
            }
            self.events.append(payload)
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


def _seed(session: Session) -> tuple[Any, dict[str, UUID]]:
    categories: dict[str, UUID] = {}
    for index, (name, slug) in enumerate(
        [
            ("Tops", "tops"),
            ("Bottoms", "bottoms"),
            ("Dresses", "dresses"),
            ("Shoes", "shoes"),
            ("Outerwear", "outerwear"),
            ("Accessories", "accessories"),
        ],
        start=1,
    ):
        category_id = UUID(f"bbbbbbbb-bbbb-4bbb-8bbb-{index:012d}")
        session.add(
            Category(
                id=category_id,
                name=name,
                slug=slug,
                sort_order=index,
                is_system=True,
            )
        )
        categories[slug] = category_id
    session.commit()

    user = UserRepository(session).create(
        email=f"tokens-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("benchmark-password"),
        display_name="Token Bench",
    )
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
        ("dresses", "Floral Summer Dress", "multicolor", "Summer", "Casual"),
        ("shoes", "Black Leather Heels", "black", "All", "Evening"),
        ("shoes", "Nude Court Heels", "beige", "All", "Wedding"),
        ("shoes", "White Sneakers", "white", "Summer", "Casual"),
        ("shoes", "Brown Loafers", "brown", "All", "Work"),
        ("outerwear", "Navy Blazer", "navy", "All", "Work"),
        ("accessories", "Structured Black Tote", "black", "All", "Work"),
    ]
    for slug, name, color, season, occasion in items:
        clothing.create(
            user.id,
            {
                "category_id": categories[slug],
                "name": name,
                "color": color,
                "season": season,
                "occasion": occasion,
                "is_favorite": False,
                "tags": [],
            },
        )
    return user, categories


def _build_service(session: Session) -> AdelleService:
    style_provider = StyleKnowledgeProvider()
    clothing_repo = ClothingItemRepository(session)
    outfit_repo = OutfitRepository(session)
    embedding = build_ollama_embedding_service(
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    vector_store = LocalVectorStore(
        storage_path=OUTPUT_DIR / f"token_rag_{uuid.uuid4().hex[:8]}.json"
    )
    ingester = KnowledgeDocumentIngester(
        style_knowledge_provider=style_provider,
        embedding_service=embedding,
        vector_store=vector_store,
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
        knowledge_retriever=KnowledgeRetriever(
            embedding_service=embedding,
            vector_store=vector_store,
            document_ingester=ingester,
            default_top_k=settings.rag_top_k,
        ),
        prompt_builder=PromptBuilder(PromptRegistry()),
        response_validator=ResponseValidator(),
        response_enricher=ResponseEnricher(),
        llm_gateway=llm,
        prompt_registry=PromptRegistry(),
        fashion_intelligence_engine=FashionIntelligenceEngine(style_provider),
        outfit_candidate_engine=RuleBasedOutfitCandidateEngine(),
        fashion_reasoning_agent=AdeleFashionReasoningAgent(llm_gateway=llm),
        outfit_fashion_intelligence_engine=OutfitFashionIntelligenceEngine(),
        outfit_wardrobe_provider=CachedOutfitWardrobeProvider(
            clothing_item_repository=clothing_repo,
            wardrobe_version_service=wardrobe_version,
            wardrobe_index_cache=WardrobeIndexCache(),
        ),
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


def main() -> int:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()

    capture = TokenCaptureHandler()
    logging.getLogger().addHandler(capture)
    logging.getLogger("app.ai.services.prompt_token_metrics").setLevel(logging.INFO)
    logging.getLogger("app.ai.gateway.ollama_gateway").setLevel(logging.INFO)

    user, _ = _seed(session)
    service = _build_service(session)

    scenarios = [
        ("casual", "Build me a casual weekend outfit.", "casual", None),
        ("business", "Create a polished black office outfit.", "work", None),
        ("wedding", "Build me an elegant wedding guest outfit.", "wedding", None),
        ("creative", "Build a very bold and colorful look.", "evening", None),
        ("seasonal", "Build me a summer outfit for vacation.", "vacation", "summer"),
        ("office_followup_base", "Suggest a refined outfit for work.", "work", None),
    ]

    rows: list[dict[str, Any]] = []
    for name, content, occasion, season in scenarios:
        conversation = ConversationRepository(session).create(user.id, name)
        before = len(capture.events)
        before_ollama = len(capture.ollama_events)
        started = time.perf_counter()
        response = service.send_message(
            user,
            conversation.id,
            MessageCreateRequest(
                content=content,
                requested_occasion=occasion,
                requested_season=season,
            ),
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        token_events = capture.events[before:]
        token_event = token_events[-1] if token_events else {}
        ollama_events = capture.ollama_events[before_ollama:]
        prompt_eval = sum(
            int(e["prompt_eval_ms"]) for e in ollama_events if e.get("prompt_eval_ms") is not None
        )
        eval_ms = sum(int(e["eval_ms"]) for e in ollama_events if e.get("eval_ms") is not None)
        row = {
            "name": name,
            "content": content,
            "elapsed_ms": elapsed_ms,
            "intent": response.intent.value,
            "intent_source": response.intent_source,
            "tokens": token_event,
            "ollama": {
                "calls": len(ollama_events),
                "prompt_eval_ms": prompt_eval if ollama_events else None,
                "eval_ms": eval_ms if ollama_events else None,
                "events": ollama_events,
            },
        }
        rows.append(row)
        print(
            f"{name}: total_in={token_event.get('total_input_tokens')} "
            f"out={token_event.get('output_tokens')} "
            f"system={token_event.get('system_prompt_tokens')} "
            f"wardrobe={token_event.get('wardrobe_context_tokens')} "
            f"rag={token_event.get('rag_tokens')} "
            f"brief={token_event.get('stylist_brief_tokens')} "
            f"elapsed={elapsed_ms}ms "
            f"ttft={prompt_eval}ms gen={eval_ms}ms"
        )

    measured = [row for row in rows if row["tokens"].get("total_input_tokens")]
    averages = {
        field: mean(int(row["tokens"].get(field) or 0) for row in measured)
        for field in TOKEN_FIELDS
    }
    section_fields = [
        "system_prompt_tokens",
        "wardrobe_context_tokens",
        "conversation_history_tokens",
        "rag_tokens",
        "fashion_reasoning_tokens",
        "user_message_tokens",
        "few_shot_tokens",
        "stylist_brief_tokens",
    ]
    # Largest contributor among input sections (excluding total)
    largest = max(section_fields, key=lambda field: averages[field])

    # Latency model from prior benchmark: main LLM ~89% of full path, ~40.7s avg
    # Use observed elapsed and attribute all of it to main LLM for savings estimate
    # when only prompt size changes: savings ≈ elapsed * 0.25 * (section/total_input)
    savings: dict[str, float] = {}
    for field in section_fields:
        estimated: list[float] = []
        for row in measured:
            total_in = int(row["tokens"].get("total_input_tokens") or 0) or 1
            section = int(row["tokens"].get(field) or 0)
            elapsed = float(row["elapsed_ms"])
            # Assume generation latency scales linearly with input tokens for the
            # section share; 25% cut of that section reduces input by section*0.25.
            estimated.append(elapsed * (section / total_in) * 0.25)
        savings[field] = mean(estimated) if estimated else 0.0

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "estimator": "chars_div_4",
        "model": settings.ollama_model,
        "label": "after_prompt_compression",
        "results": rows,
        "averages": averages,
        "avg_elapsed_ms": mean(float(row["elapsed_ms"]) for row in measured) if measured else 0,
        "avg_first_token_ms": mean(
            float(row["ollama"]["prompt_eval_ms"] or 0)
            for row in measured
            if row.get("ollama", {}).get("prompt_eval_ms") is not None
        )
        if any(row.get("ollama", {}).get("prompt_eval_ms") is not None for row in measured)
        else None,
        "avg_generation_ms": mean(
            float(row["ollama"]["eval_ms"] or 0)
            for row in measured
            if row.get("ollama", {}).get("eval_ms") is not None
        )
        if any(row.get("ollama", {}).get("eval_ms") is not None for row in measured)
        else None,
        "largest_contributor": largest,
        "estimated_latency_savings_ms_if_section_cut_25pct": savings,
    }
    out = OUTPUT_DIR / "adelle_prompt_token_benchmark.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nWrote {out}")
    print("Averages:", json.dumps(averages, indent=2))
    print("Largest contributor:", largest)
    print("Estimated savings (ms) if section cut 25%:", json.dumps(savings, indent=2))
    session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
