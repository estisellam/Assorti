"""Repository-backed preference learning provider."""

from __future__ import annotations

from uuid import UUID

from app.ai.preference_learning.schemas import UserPreferenceProfile
from app.ai.preference_learning.service import (
    GarmentLearningSnapshot,
    OutfitLearningSnapshot,
    PreferenceLearningInput,
    PreferenceLearningService,
)
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, LearnedPreferencesContext
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.outfit_repository import OutfitRepository
from app.repositories.user_repository import UserRepository


class RepositoryPreferenceLearningProvider:
    """Build preference profiles from existing wardrobe and conversation data."""

    def __init__(
        self,
        *,
        preference_service: PreferenceLearningService,
        user_repository: UserRepository,
        clothing_item_repository: ClothingItemRepository,
        outfit_repository: OutfitRepository,
        conversation_repository: ConversationRepository,
        max_outfits: int = 40,
        max_garments: int = 250,
        max_messages: int = 40,
    ) -> None:
        self._preference_service = preference_service
        self._user_repository = user_repository
        self._clothing_item_repository = clothing_item_repository
        self._outfit_repository = outfit_repository
        self._conversation_repository = conversation_repository
        self._max_outfits = max_outfits
        self._max_garments = max_garments
        self._max_messages = max_messages

    def get_profile_for_user(
        self,
        user_id: UUID,
        *,
        conversation_history: list[ConversationHistoryEntry] | None = None,
    ) -> UserPreferenceProfile:
        """Return a structured preference profile for one user."""
        return self._preference_service.build_profile(
            self._load_input(user_id, conversation_history=conversation_history)
        )

    def get_for_user(self, user_id: UUID) -> LearnedPreferencesContext:
        """Return legacy learned preferences derived from the structured profile."""
        profile = self.get_profile_for_user(user_id)
        return self._preference_service.to_learned_context(profile)

    def _load_input(
        self,
        user_id: UUID,
        *,
        conversation_history: list[ConversationHistoryEntry] | None = None,
    ) -> PreferenceLearningInput:
        user = self._user_repository.get_by_id(user_id)
        if user is None:
            return PreferenceLearningInput(conversation_history=list(conversation_history or []))
        garments = self._clothing_item_repository.list_all_by_user(user_id)[: self._max_garments]
        outfits = self._outfit_repository.list_context_outfits_by_user(
            user_id,
            limit=self._max_outfits,
        )
        conversations = self._conversation_repository.list_by_user(
            user_id,
            page=1,
            page_size=5,
        )
        history: list[ConversationHistoryEntry] = list(conversation_history or [])
        if not history:
            for record in conversations:
                messages = self._conversation_repository.list_recent_messages_by_conversation_and_user(
                    record.conversation.id,
                    user_id,
                    limit=self._max_messages,
                )
                for message in messages:
                    history.append(
                        ConversationHistoryEntry(
                            role=message.role,
                            content=message.content,
                            created_at=message.created_at,
                            outfit_generated=bool(message.structured_payload),
                            generated_outfit_item_ids=self._extract_generated_item_ids(message.structured_payload),
                        )
                    )

        return PreferenceLearningInput(
            stored_preferences=user.style_preferences,
            garments=[
                GarmentLearningSnapshot(
                    id=garment.id,
                    name=garment.name,
                    category=garment.category.name if garment.category else "",
                    color=garment.color,
                    is_favorite=garment.is_favorite,
                    fashion_metadata=self._parse_metadata(garment.fashion_metadata),
                    updated_at=garment.updated_at,
                )
                for garment in garments
            ],
            outfits=[
                OutfitLearningSnapshot(
                    id=outfit.id,
                    is_favorite=outfit.is_favorite,
                    style_label=outfit.style_label,
                    color_strategy=outfit.color_strategy,
                    generated_by=outfit.generated_by,
                    item_ids=tuple(
                        link.clothing_item_id
                        for link in outfit.outfit_items
                        if link.clothing_item_id is not None
                    ),
                    updated_at=outfit.updated_at,
                )
                for outfit in outfits
            ],
            conversation_history=sorted(
                history,
                key=lambda entry: entry.created_at or entry.created_at,
            ),
        )

    @staticmethod
    def _parse_metadata(payload: dict | None) -> GarmentFashionMetadata | None:
        if not payload:
            return None
        try:
            return GarmentFashionMetadata.model_validate(payload)
        except Exception:
            return None

    @staticmethod
    def _extract_generated_item_ids(payload: dict | None) -> list[UUID]:
        if not payload:
            return []
        generated = payload.get("generated_outfit") or payload.get("generatedOutfit")
        if not isinstance(generated, dict):
            return []
        raw_ids = generated.get("item_ids") or generated.get("itemIds") or []
        if not isinstance(raw_ids, list):
            return []
        parsed: list[UUID] = []
        for entry in raw_ids:
            try:
                parsed.append(UUID(str(entry)))
            except ValueError:
                continue
        return parsed
