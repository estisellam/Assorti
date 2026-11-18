"""Convert fashion knowledge and wardrobe context into RAG documents."""

from __future__ import annotations

import logging
from uuid import UUID

from app.ai.cache.account_erasure import register_cache, require_snapshot_access, snapshot_access, synchronized_snapshots
from app.ai.knowledge.loader import FashionKnowledgeLoader
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.schemas import IndexedDocument, RagCollection
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.schemas.wardrobe_context import OutfitContext, WardrobeContext, WardrobeItemContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider

logger = logging.getLogger(__name__)


class KnowledgeDocumentIngester:
    """Build and index documents for semantic retrieval."""

    def __init__(
        self,
        *,
        style_knowledge_provider: StyleKnowledgeProvider,
        embedding_service: EmbeddingService,
        vector_store: LocalVectorStore,
    ) -> None:
        self._style_knowledge_provider = style_knowledge_provider
        self._fashion_knowledge_loader = FashionKnowledgeLoader()
        self._embedding_service = embedding_service
        self._vector_store = vector_store
        self._global_index_built = False
        self._user_index_versions: dict[UUID, str] = {}
        register_cache(self)

    def ensure_global_index(self) -> None:
        """Index shared fashion knowledge once per process."""
        if self._global_index_built:
            logger.info("rag_global_index skipped reason=already_built")
            return
        documents = self._build_global_documents()
        logger.info("rag_global_index building document_count=%d", len(documents))
        self._vector_store.upsert(self._embed_documents(documents))
        self._global_index_built = True

    def index_user_context(
        self,
        *,
        user_id: UUID,
        wardrobe_context: WardrobeContext,
        wardrobe_version: str | None = None,
    ) -> None:
        """Refresh user-scoped wardrobe and outfit documents when the wardrobe changes."""
        require_snapshot_access(user_id)
        version_token = wardrobe_version or self.wardrobe_fingerprint(wardrobe_context)
        cached_version = self._user_index_versions.get(user_id)
        if cached_version == version_token:
            logger.info(
                "rag_index_user_context skipped user_id=%s version=%s reason=unchanged",
                user_id,
                version_token,
            )
            return
        documents = self._build_user_documents(user_id, wardrobe_context)
        if documents:
            logger.info(
                "rag_index_user_context rebuilding user_id=%s version=%s document_count=%d",
                user_id,
                version_token,
                len(documents),
            )
            self._vector_store.upsert(self._embed_documents(documents))
        else:
            logger.info(
                "rag_index_user_context empty user_id=%s version=%s",
                user_id,
                version_token,
            )
        with snapshot_access(user_id) as allowed:
            if allowed:
                self._user_index_versions[user_id] = version_token
        require_snapshot_access(user_id)

    @staticmethod
    def wardrobe_fingerprint(wardrobe_context: WardrobeContext) -> str:
        """Build a stable fingerprint for the indexed wardrobe snapshot."""
        item_ids: set[str] = set()
        for collection in (
            wardrobe_context.wardrobe_items,
            wardrobe_context.favorite_items,
            wardrobe_context.recently_added,
        ):
            for item in collection:
                item_ids.add(str(item.id))
        outfit_ids = {
            str(outfit.id)
            for outfit in (*wardrobe_context.saved_outfits, *wardrobe_context.favorite_outfits)
        }
        summary = wardrobe_context.wardrobe_summary
        return (
            f"{summary.total_items}:{summary.total_outfits}:"
            f"{','.join(sorted(item_ids))}:{','.join(sorted(outfit_ids))}"
        )

    def _embed_documents(self, documents: list[IndexedDocument]) -> list[IndexedDocument]:
        embedded: list[IndexedDocument] = []
        for document in documents:
            existing = self._vector_store.get_document(document.id)
            if (
                existing is not None
                and existing.text == document.text
                and existing.embedding
            ):
                logger.debug(
                    "rag_embedding_skipped document_id=%s reason=unchanged",
                    document.id,
                )
                embedded.append(existing)
                continue
            embedded.append(
                document.model_copy(
                    update={"embedding": self._embedding_service.embed(document.text)}
                )
            )
        return embedded

    def _build_global_documents(self) -> list[IndexedDocument]:
        provider = self._style_knowledge_provider
        documents: list[IndexedDocument] = []

        for profile in provider.get_style_profiles():
            documents.append(
                IndexedDocument(
                    id=f"style-profile:{profile.id}",
                    collection=RagCollection.STYLE_PROFILES,
                    text=self._join_text(
                        f"Style profile {profile.name}.",
                        profile.description,
                        f"Aliases: {', '.join(profile.aliases)}." if profile.aliases else "",
                        f"Preferred colors: {', '.join(profile.preferred_colors)}.",
                        f"Preferred categories: {', '.join(profile.preferred_categories)}.",
                        f"Preferred materials: {', '.join(profile.preferred_materials)}.",
                        f"Preferred silhouettes: {', '.join(profile.preferred_silhouettes)}.",
                        f"Preferred occasions: {', '.join(profile.preferred_occasions)}.",
                        f"Preferred layering: {', '.join(profile.preferred_layering)}.",
                        f"Creativity range: {profile.acceptable_creativity_min}-{profile.acceptable_creativity_max}.",
                        " ".join(profile.styling_guidelines),
                    ),
                    metadata={"profile_id": profile.id, "name": profile.name},
                )
            )

        for harmony in provider.get_color_harmonies():
            documents.append(
                IndexedDocument(
                    id=f"color-harmony:{harmony.id}",
                    collection=RagCollection.COLOR_HARMONY,
                    text=self._join_text(
                        f"Color harmony {harmony.name}.",
                        f"Colors: {', '.join(harmony.colors)}.",
                        f"Pairings: {'; '.join(', '.join(pair) for pair in harmony.pairings)}.",
                        harmony.guidance,
                    ),
                    metadata={"harmony_id": harmony.id, "name": harmony.name},
                )
            )

        for rule in provider.get_outfit_composition_rules():
            documents.append(
                IndexedDocument(
                    id=f"outfit-rule:{rule.id}",
                    collection=RagCollection.OUTFIT_RULES,
                    text=self._join_text(
                        f"Outfit rule {rule.name}.",
                        rule.description,
                        f"Required categories: {', '.join(rule.required_categories)}.",
                        f"Optional categories: {', '.join(rule.optional_categories)}.",
                    ),
                    metadata={"rule_id": rule.id, "name": rule.name},
                )
            )

        for rule in provider.get_compatibility_rules():
            documents.append(
                IndexedDocument(
                    id=f"compatibility-rule:{rule.id}",
                    collection=RagCollection.OUTFIT_RULES,
                    text=self._join_text(
                        f"Compatibility rule {rule.name}.",
                        rule.rule,
                        f"Severity: {rule.severity}.",
                    ),
                    metadata={"rule_id": rule.id, "name": rule.name},
                )
            )

        for dress_code in provider.get_dress_codes():
            documents.append(
                IndexedDocument(
                    id=f"dress-code:{dress_code.id}",
                    collection=RagCollection.DRESS_CODES,
                    text=self._join_text(
                        f"Dress code {dress_code.name}.",
                        dress_code.guidance,
                        f"Allowed categories: {', '.join(dress_code.allowed_categories)}.",
                        f"Avoid categories: {', '.join(dress_code.avoid_categories)}.",
                    ),
                    metadata={"dress_code_id": dress_code.id, "name": dress_code.name},
                )
            )

        for season in provider.get_seasonal_rules():
            documents.append(
                IndexedDocument(
                    id=f"seasonal-rule:{season.id}",
                    collection=RagCollection.SEASONAL_RULES,
                    text=self._join_text(
                        f"Seasonal rule {season.name}.",
                        season.guidance,
                        f"Preferred materials: {', '.join(season.preferred_materials)}.",
                        f"Preferred layers: {', '.join(season.preferred_layers)}.",
                        f"Palette: {', '.join(season.palette)}.",
                    ),
                    metadata={"season_id": season.id, "name": season.name},
                )
            )

        for chunk in self._fashion_knowledge_loader.load_chunks():
            documents.append(
                IndexedDocument(
                    id=chunk.id,
                    collection=RagCollection.FASHION_GUIDES,
                    text=self._join_text(
                        f"Fashion guide {chunk.title}.",
                        chunk.content,
                    ),
                    metadata={
                        "topic": chunk.topic,
                        "source_file": chunk.source_file,
                        "tags": chunk.tags,
                    },
                )
            )

        return documents

    def _build_user_documents(
        self,
        user_id: UUID,
        wardrobe_context: WardrobeContext,
    ) -> list[IndexedDocument]:
        documents: list[IndexedDocument] = []
        seen_ids: set[str] = set()

        for source_name, items in (
            ("wardrobe", wardrobe_context.wardrobe_items),
            ("favorite", wardrobe_context.favorite_items),
            ("recent", wardrobe_context.recently_added),
        ):
            for item in items:
                document = self._build_item_document(user_id, item, source_name)
                if document.id not in seen_ids:
                    documents.append(document)
                    seen_ids.add(document.id)

        for source_name, outfits in (
            ("saved", wardrobe_context.saved_outfits),
            ("favorite", wardrobe_context.favorite_outfits),
        ):
            for outfit in outfits:
                document = self._build_outfit_document(user_id, outfit, source_name)
                if document.id not in seen_ids:
                    documents.append(document)
                    seen_ids.add(document.id)

        summary = wardrobe_context.wardrobe_summary
        if summary.total_items or summary.total_outfits:
            documents.append(
                IndexedDocument(
                    id=f"wardrobe-summary:{user_id}",
                    collection=RagCollection.WARDROBE_METADATA,
                    user_id=user_id,
                    text=self._join_text(
                        "Wardrobe summary.",
                        f"Total items: {summary.total_items}.",
                        f"Total outfits: {summary.total_outfits}.",
                        f"Favorite items: {summary.favorite_items_count}.",
                        f"Underrepresented categories: {', '.join(wardrobe_context.underrepresented_categories)}.",
                    ),
                    metadata={"kind": "summary"},
                )
            )

        return documents

    @staticmethod
    def _build_item_document(
        user_id: UUID,
        item: WardrobeItemContext,
        source_name: str,
    ) -> IndexedDocument:
        return IndexedDocument(
            id=f"wardrobe-item:{user_id}:{item.id}",
            collection=RagCollection.WARDROBE_METADATA,
            user_id=user_id,
            text=KnowledgeDocumentIngester._join_text(
                f"Wardrobe item {item.name}.",
                f"Category: {item.category}.",
                f"Color: {item.color or 'unspecified'}.",
                f"Season: {item.season or 'unspecified'}.",
                f"Occasion: {item.occasion or 'unspecified'}.",
                f"Brand: {item.brand or 'unspecified'}.",
                f"Favorite: {'yes' if item.is_favorite else 'no'}.",
                f"Source: {source_name}.",
            ),
            metadata={"item_id": str(item.id), "source": source_name},
        )

    @staticmethod
    def _build_outfit_document(
        user_id: UUID,
        outfit: OutfitContext,
        source_name: str,
    ) -> IndexedDocument:
        return IndexedDocument(
            id=f"outfit:{user_id}:{outfit.id}",
            collection=RagCollection.OUTFIT_KNOWLEDGE,
            user_id=user_id,
            text=KnowledgeDocumentIngester._join_text(
                f"Saved outfit {outfit.name}.",
                f"Season: {outfit.season or 'unspecified'}.",
                f"Occasion: {outfit.occasion or 'unspecified'}.",
                f"Favorite: {'yes' if outfit.is_favorite else 'no'}.",
                f"Item count: {len(outfit.item_ids)}.",
                f"Source: {source_name}.",
            ),
            metadata={"outfit_id": str(outfit.id), "source": source_name},
        )

    @staticmethod
    def _join_text(*parts: str) -> str:
        return " ".join(part.strip() for part in parts if part and part.strip())

    @synchronized_snapshots
    def _discard_user(self, user_id: UUID) -> None:
        self._user_index_versions.pop(user_id, None)
