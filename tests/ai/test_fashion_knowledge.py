"""Tests for professional fashion knowledge retrieval."""

from app.ai.fashion_knowledge.loader import ProfessionalKnowledgeLoader
from app.ai.fashion_knowledge.registry import FashionKnowledgeRegistry
from app.ai.fashion_knowledge.retriever import FashionKnowledgeRetriever
from app.ai.fashion_knowledge.schemas import (
    KnowledgeEvaluationContext,
    KnowledgeItem,
    ProfessionalKnowledgeModule,
)


class TestProfessionalKnowledgeLoader:
    """Data-driven knowledge module loading."""

    def test_loads_all_professional_modules(self) -> None:
        loader = ProfessionalKnowledgeLoader()
        module_ids = set(loader.list_module_ids())
        assert "color_theory" in module_ids
        assert "style_theory" in module_ids
        assert "fabric_texture" in module_ids
        assert "dress_code" in module_ids
        assert "body_proportion" in module_ids

    def test_color_theory_contains_harmony_principles(self) -> None:
        module = ProfessionalKnowledgeLoader().get("color_theory")
        assert module is not None
        principle_names = {entry.name for entry in module.principles}
        assert "Analogous Harmony" in principle_names
        assert "60-30-10 Rule" in principle_names


class TestFashionKnowledgeRetriever:
    """Targeted knowledge retrieval by occasion and context."""

    def test_wedding_retrieves_dress_code_and_style_modules(self) -> None:
        retriever = FashionKnowledgeRetriever()
        bundle = retriever.retrieve(
            KnowledgeEvaluationContext(
                user_message="Wedding guest outfit",
                occasion="wedding",
                season="summer",
                style="quiet_luxury",
                candidate_colors=("blush", "nude"),
                candidate_materials=("silk", "linen"),
                candidate_styles=("quiet luxury",),
            )
        )
        module_ids = {knowledge_slice.module_id for knowledge_slice in bundle.retrieved_slices}
        assert "dress_code" in module_ids
        assert "color_theory" in module_ids
        assert "style_theory" in module_ids
        assert "body_proportion" not in module_ids

    def test_wedding_slice_includes_relevant_dress_code(self) -> None:
        retriever = FashionKnowledgeRetriever()
        bundle = retriever.retrieve(
            KnowledgeEvaluationContext(
                user_message="Wedding guest outfit",
                occasion="wedding",
                style="quiet_luxury",
            )
        )
        dress_slice = next(
            slice_
            for slice_ in bundle.retrieved_slices
            if slice_.module_id == "dress_code"
        )
        assert any(code.id == "wedding" for code in dress_slice.dress_codes)

    def test_style_slice_filters_to_requested_style(self) -> None:
        retriever = FashionKnowledgeRetriever()
        bundle = retriever.retrieve(
            KnowledgeEvaluationContext(
                user_message="Quiet luxury dinner",
                occasion="dinner",
                style="quiet_luxury",
            )
        )
        style_slice = next(
            slice_
            for slice_ in bundle.retrieved_slices
            if slice_.module_id == "style_theory"
        )
        assert any(profile.id == "quiet_luxury" for profile in style_slice.styles)

    def test_does_not_load_entire_knowledge_base_for_casual(self) -> None:
        retriever = FashionKnowledgeRetriever()
        bundle = retriever.retrieve(
            KnowledgeEvaluationContext(
                user_message="Casual weekend look",
                occasion="casual",
            )
        )
        module_ids = {knowledge_slice.module_id for knowledge_slice in bundle.retrieved_slices}
        assert "color_theory" in module_ids
        assert "style_theory" in module_ids
        assert len(module_ids) <= 4


class TestFashionKnowledgeRegistry:
    """Registry facade and extensibility."""

    def test_builds_relevant_bundle(self) -> None:
        registry = FashionKnowledgeRegistry()
        bundle = registry.build_bundle(
            KnowledgeEvaluationContext(
                user_message="What should I wear to the office?",
                occasion="work",
                season="autumn",
                style="quiet_luxury",
                candidate_colors=("navy", "cream"),
                candidate_materials=("wool", "leather"),
                candidate_styles=("quiet luxury",),
                candidate_categories=("blazer", "trousers", "loafers"),
            )
        )
        assert bundle.retrieved_slices
        assert any(principle.principle for principle in bundle.principles)

    def test_supports_registering_new_module(self) -> None:
        loader = ProfessionalKnowledgeLoader()
        retriever = FashionKnowledgeRetriever(loader=loader)
        registry = FashionKnowledgeRegistry(loader=loader, retriever=retriever)
        registry.register_module(
            ProfessionalKnowledgeModule(
                module_id="trend_knowledge",
                name="Trend Knowledge",
                principles=[
                    KnowledgeItem(
                        id="contemporary_edge",
                        name="Contemporary Edge",
                        description="Use trend knowledge sparingly for editorial requests.",
                        tags=["editorial"],
                    )
                ],
            )
        )
        module_ids = set(registry.list_module_ids())
        assert "trend_knowledge" in module_ids
