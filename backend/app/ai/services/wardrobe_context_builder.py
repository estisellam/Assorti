"""Secure wardrobe-scoped context assembly for Adèle."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from app.ai.cache.account_erasure import erase_account_snapshots, require_snapshot_access
from app.core.exceptions import InvalidTokenError
from app.ai.cache.wardrobe_context_cache import WardrobeContextCache, WardrobeContextCacheKey
from app.ai.cache.wardrobe_version import WardrobeVersionService
from app.ai.schemas.intent import AdelleIntent
from app.ai.recommendation.outfit_request_state import conversation_history_entry_from_message
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.schemas.wardrobe_context import (
    CalendarEventContext,
    CategoryCount,
    ColorCount,
    ContextRequestOptions,
    ConversationHistoryEntry,
    LearnedPreferencesContext,
    OutfitContext,
    SeasonCount,
    StyleKnowledgeContext,
    StylePreferenceScore,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeContextRequest,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.security.user_isolation import assert_matching_user_scope
from app.ai.services.learned_preferences_provider import LearnedPreferencesProvider
from app.ai.preference_learning.service import PreferenceLearningService
from app.ai.style_knowledge.provider import StyleKnowledgeProvider
from app.ai.style_knowledge.schemas import ColorHarmonyGroup
from app.core.exceptions import ConversationNotFoundError
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.user import User
from app.repositories.clothing_item_repository import (
    ClothingItemFilters,
    ClothingItemRepository,
)
from app.ai.wardrobe_index.mapper import map_clothing_items
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.outfit_repository import OutfitFilters, OutfitRepository
from app.repositories.user_repository import UserRepository


class WardrobeContextBuilder:
    """Builds typed, user-scoped wardrobe context for Adèle."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        clothing_item_repository: ClothingItemRepository,
        outfit_repository: OutfitRepository,
        conversation_repository: ConversationRepository,
        style_knowledge_provider: StyleKnowledgeProvider,
        learned_preferences_provider: LearnedPreferencesProvider,
        wardrobe_context_cache: WardrobeContextCache | None = None,
        wardrobe_version_service: WardrobeVersionService | None = None,
        calendar_event_service: object | None = None,
    ) -> None:
        self._user_repository = user_repository
        self._clothing_item_repository = clothing_item_repository
        self._outfit_repository = outfit_repository
        self._conversation_repository = conversation_repository
        self._style_knowledge_provider = style_knowledge_provider
        self._learned_preferences_provider = learned_preferences_provider
        self._wardrobe_context_cache = wardrobe_context_cache
        self._wardrobe_version_service = wardrobe_version_service
        self._calendar_event_service = calendar_event_service

    def build(self, request: WardrobeContextRequest) -> WardrobeContext:
        """Build intent-aware wardrobe context for the authenticated user."""
        self._require_snapshot_owner(request.authenticated_user_id)
        context = self._build(request)
        self._require_snapshot_owner(request.authenticated_user_id)
        return context

    def _require_snapshot_owner(self, user_id: UUID) -> None:
        require_snapshot_access(user_id)
        if not self._user_repository.exists_by_id(user_id):
            erase_account_snapshots(user_id)
            raise InvalidTokenError()

    def _build(self, request: WardrobeContextRequest) -> WardrobeContext:
        styling_target_date, scheduled_events = self._resolve_scheduled_events(request)
        calendar_event = scheduled_events[0] if scheduled_events else None
        if calendar_event is not None and not request.requested_occasion:
            request = request.model_copy(update={"requested_occasion": calendar_event.occasion})

        wardrobe_version = self._resolve_wardrobe_version(request.authenticated_user_id)
        cache_key = self._build_cache_key(request, wardrobe_version)
        if self._wardrobe_context_cache is not None:
            cached = self._wardrobe_context_cache.get(cache_key)
            if cached is not None:
                self._attach_conversation_history(cached, request)
                self._refresh_learned_preference_profile(cached, request.authenticated_user_id)
                cached.calendar_event = calendar_event
                cached.scheduled_events = scheduled_events
                cached.styling_target_date = styling_target_date
                return cached

        context = self._build_fresh_context(request)
        context.calendar_event = calendar_event
        context.scheduled_events = scheduled_events
        context.styling_target_date = styling_target_date
        if self._wardrobe_context_cache is not None:
            storable = context.model_copy(deep=True)
            storable.conversation_history = []
            storable.recent_looks = []
            storable.calendar_event = None
            storable.scheduled_events = []
            storable.styling_target_date = None
            self._wardrobe_context_cache.set(cache_key, storable)
        return context

    def _resolve_wardrobe_version(self, user_id: UUID) -> str:
        if self._wardrobe_version_service is None:
            return "none"
        return self._wardrobe_version_service.compute_signature(user_id).token

    @staticmethod
    def _build_cache_key(
        request: WardrobeContextRequest,
        wardrobe_version: str,
    ) -> WardrobeContextCacheKey:
        return WardrobeContextCacheKey(
            user_id=request.authenticated_user_id,
            intent=request.intent,
            wardrobe_version=wardrobe_version,
            requested_style=request.requested_style,
            requested_occasion=request.requested_occasion,
            requested_season=request.requested_season,
        )

    def _build_fresh_context(self, request: WardrobeContextRequest) -> WardrobeContext:
        """Build wardrobe context without reading from cache."""
        user = self._load_scoped_user(request.authenticated_user_id)
        learned = self._learned_preferences_provider.get_for_user(user.id)
        preferences = self._build_user_preferences(user, request, learned)
        from app.ai.wardrobe_intelligence.schemas import GoalProfile

        goal_profile = GoalProfile.from_sources(stored_preferences=user.style_preferences)

        summary = WardrobeSummary(
            total_items=self._clothing_item_repository.count_by_user(
                user.id,
                ClothingItemFilters(),
            ),
            total_outfits=self._outfit_repository.count_by_user(user.id, OutfitFilters()),
            favorite_items_count=self._clothing_item_repository.count_favorites_by_user(user.id),
        )

        category_breakdown = self._category_breakdown(user.id)
        color_distribution = self._color_distribution(user.id)
        season_distribution = self._season_distribution(user.id)
        underrepresented = self._underrepresented_categories(category_breakdown)

        context = WardrobeContext(
            intent=request.intent,
            user_preferences=preferences,
            wardrobe_summary=summary,
            category_breakdown=category_breakdown,
            color_distribution=color_distribution,
            season_distribution=season_distribution,
            underrepresented_categories=underrepresented,
            learned_preferences=learned,
            goal_profile=goal_profile if goal_profile.has_active_goals() else None,
            item_evaluation_metadata=request.item_evaluation_metadata,
        )

        self._apply_intent_sections(context, request, user)
        self._attach_conversation_history(context, request)
        self._refresh_learned_preference_profile(context, user.id)
        return context

    @staticmethod
    def detect_temporal_query(
        message: str,
        *,
        now: datetime | None = None,
    ) -> date | None:
        """Return the calendar day implied by a temporal query, if any."""
        from app.ai.recommendation.calendar_styling import parse_styling_target_date

        return parse_styling_target_date(message, now=now)

    def resolve_scheduled_events(
        self,
        user: User,
        message: str,
        *,
        now: datetime | None = None,
    ) -> tuple[date | None, list[CalendarEventContext]]:
        """Load all scheduled events for a temporal query and extract styling attributes."""
        if self._calendar_event_service is None:
            return None, []
        target_day = self.detect_temporal_query(message, now=now)
        if target_day is None:
            return None, []

        get_events = getattr(self._calendar_event_service, "get_events_for_date_range", None)
        if not callable(get_events):
            get_events = getattr(self._calendar_event_service, "list_events_for_day", None)
        if not callable(get_events):
            return None, []

        events = sorted(get_events(user, target_day), key=lambda event: event.starts_at)
        if not events:
            return target_day, []

        from app.ai.recommendation.calendar_styling import classify_occasion_type

        contexts = [
            CalendarEventContext(
                event_id=event.id,
                event_title=event.title.strip(),
                occasion=event.occasion.strip(),
                dress_code=event.dress_code.strip() if event.dress_code else None,
                event_date=target_day,
                location=event.location,
                starts_at=event.starts_at,
                all_day=event.all_day,
                occasion_type=classify_occasion_type(
                    event.occasion,
                    title=event.title,
                ),
            )
            for event in events
        ]
        return target_day, contexts

    def resolve_scheduled_event(
        self,
        user: User,
        message: str,
        *,
        now: datetime | None = None,
    ) -> CalendarEventContext | None:
        """Load the primary scheduled event for a temporal query."""
        _, events = self.resolve_scheduled_events(user, message, now=now)
        return events[0] if events else None

    def _resolve_scheduled_events(
        self,
        request: WardrobeContextRequest,
    ) -> tuple[date | None, list[CalendarEventContext]]:
        message = (request.user_message or "").strip()
        if not message:
            return None, []
        user = self._load_scoped_user(request.authenticated_user_id)
        return self.resolve_scheduled_events(user, message)

    def _refresh_learned_preference_profile(
        self,
        context: WardrobeContext,
        user_id: UUID,
    ) -> None:
        """Recompute learned taste from wardrobe plus the current conversation."""
        profile = self._learned_preferences_provider.get_profile_for_user(
            user_id,
            conversation_history=context.conversation_history or None,
        )
        if profile is not None:
            context.user_preference_profile = profile
            context.learned_preferences = PreferenceLearningService().to_learned_context(profile)

    def _apply_intent_sections(
        self,
        context: WardrobeContext,
        request: WardrobeContextRequest,
        user: User,
    ) -> None:
        options = request.options
        user_id = user.id

        if request.intent == AdelleIntent.OUTFIT_RECOMMENDATION:
            all_items = [
                item
                for item in self._clothing_item_repository.list_context_items_by_user(
                    user_id,
                    limit=max(options.max_relevant_items * 4, 96),
                )
                if item.analysis_status == "confirmed"
            ]
            context.wardrobe_items = self._filter_relevant_items_balanced(
                all_items,
                request,
                limit=options.max_relevant_items,
            )
            context.favorite_items = self._map_items(
                self._clothing_item_repository.list_favorite_items_by_user(
                    user_id,
                    limit=options.max_favorite_items,
                ),
                locale=request.locale,
            )
            context.favorite_outfits = self._map_outfits(
                self._outfit_repository.list_context_outfits_by_user(
                    user_id,
                    limit=options.max_outfits,
                    favorites_only=True,
                )
            )
            context.style_knowledge = (
                self._select_style_knowledge(context, request)
                if options.include_style_knowledge
                else None
            )

        elif request.intent == AdelleIntent.WARDROBE_ANALYSIS:
            context.wardrobe_items = self._map_items(
                self._clothing_item_repository.list_context_items_by_user(
                    user_id,
                    limit=max(options.max_relevant_items * 8, 120),
                ),
                locale=request.locale,
            )
            context.favorite_items = self._map_items(
                self._clothing_item_repository.list_favorite_items_by_user(
                    user_id,
                    limit=options.max_favorite_items,
                ),
                locale=request.locale,
            )
            context.recently_added = self._map_items(
                self._clothing_item_repository.list_recent_items_by_user(
                    user_id,
                    limit=options.max_recent_items,
                ),
                locale=request.locale,
            )

        elif request.intent == AdelleIntent.SHOPPING_RECOMMENDATION:
            context.wardrobe_items = self._map_items(
                self._clothing_item_repository.list_context_items_by_user(
                    user_id,
                    limit=options.max_relevant_items,
                ),
                locale=request.locale,
            )
            context.style_knowledge = (
                self._select_style_knowledge(context, request)
                if options.include_style_knowledge
                else None
            )

        elif request.intent == AdelleIntent.ITEM_EVALUATION:
            context.wardrobe_items = self._filter_compatible_items(
                self._clothing_item_repository.list_context_items_by_user(
                    user_id,
                    limit=max(options.max_relevant_items * 2, options.max_relevant_items),
                    season=request.item_evaluation_metadata.season
                    if request.item_evaluation_metadata
                    else None,
                ),
                request,
                limit=options.max_relevant_items,
            )
            context.favorite_items = self._map_items(
                self._clothing_item_repository.list_favorite_items_by_user(
                    user_id,
                    limit=options.max_favorite_items,
                ),
                locale=request.locale,
            )
            context.style_knowledge = (
                self._select_style_knowledge(context, request)
                if options.include_style_knowledge
                else None
            )

        elif request.intent == AdelleIntent.STYLE_QUESTION:
            context.wardrobe_items = self._map_items(
                [
                    item
                    for item in self._clothing_item_repository.list_context_items_by_user(
                        user_id,
                        limit=options.max_relevant_items,
                    )
                    if item.analysis_status == "confirmed"
                ],
                locale=request.locale,
            )
            context.style_knowledge = (
                self._select_minimal_style_knowledge(request)
                if options.include_style_knowledge
                else None
            )
            return

        if request.intent in {
            AdelleIntent.OUTFIT_RECOMMENDATION,
            AdelleIntent.SHOPPING_RECOMMENDATION,
            AdelleIntent.WARDROBE_ANALYSIS,
        }:
            context.saved_outfits = self._map_outfits(
                self._outfit_repository.list_context_outfits_by_user(
                    user_id,
                    limit=options.max_outfits,
                )
            )

    def _attach_conversation_history(
        self,
        context: WardrobeContext,
        request: WardrobeContextRequest,
    ) -> None:
        recent_looks = self._recent_cross_session_looks(request.authenticated_user_id)
        context.recent_looks = recent_looks
        if request.conversation_id is None:
            return

        conversation = self._conversation_repository.get_by_id_and_user(
            request.conversation_id,
            request.authenticated_user_id,
        )
        if conversation is None:
            raise ConversationNotFoundError()

        assert_matching_user_scope(
            authenticated_user_id=request.authenticated_user_id,
            resource_user_id=conversation.user_id,
        )

        messages = self._conversation_repository.list_recent_messages_by_conversation_and_user(
            request.conversation_id,
            request.authenticated_user_id,
            limit=request.options.max_conversation_messages,
        )
        context.conversation_history = [
            conversation_history_entry_from_message(message)
            for message in messages
            if not self._is_poisoned_assistant_message(message)
        ]

    _RECENT_LOOKS_DAYS = 7

    def _recent_cross_session_looks(self, user_id: UUID) -> list[ConversationHistoryEntry]:
        """Looks from the past week (saved or planned), so new chats do not repeat them."""
        since = datetime.now(timezone.utc) - timedelta(days=self._RECENT_LOOKS_DAYS)
        try:
            rows = self._outfit_repository.list_recent_item_sets(user_id, since=since)
        except Exception:
            return []
        return [
            ConversationHistoryEntry(
                role="assistant",
                content="",
                created_at=created_at,
                outfit_generated=True,
                generated_outfit_item_ids=item_ids,
            )
            for created_at, item_ids in rows
        ]

    @staticmethod
    def _is_poisoned_assistant_message(message: object) -> bool:
        from app.ai.services.hebrew_outfit_caption import is_garbled_hebrew
        from app.models.ai_message import AIMessage

        if not isinstance(message, AIMessage):
            return False
        if message.role != "assistant":
            return False
        return is_garbled_hebrew(message.content or "")

    def _load_scoped_user(self, authenticated_user_id: UUID) -> User:
        user = self._user_repository.get_by_id(authenticated_user_id)
        if user is None:
            raise ValueError("Authenticated user could not be loaded.")
        return user

    def _build_user_preferences(
        self,
        user: User,
        request: WardrobeContextRequest,
        learned: LearnedPreferencesContext,
    ) -> UserPreferencesContext:
        stored = user.style_preferences or {}
        favorite_styles = self._normalize_list(stored.get("favorite_styles"))
        favorite_colors = self._normalize_list(stored.get("favorite_colors"))
        avoided_styles = self._normalize_list(stored.get("avoided_styles"))
        avoided_colors = self._normalize_list(stored.get("avoided_colors"))

        favorite_styles.extend(
            style for style in learned.preferred_style_profile_ids if style not in favorite_styles
        )
        favorite_colors.extend(
            color for color in learned.favorite_colors if color not in favorite_colors
        )

        rankings = self._build_style_rankings(
            requested_style=request.requested_style,
            favorite_styles=favorite_styles,
            learned_styles=learned.preferred_style_profile_ids,
        )

        return UserPreferencesContext(
            requested_style=self._normalize_style_id(request.requested_style),
            requested_occasion=request.requested_occasion,
            requested_season=request.requested_season,
            favorite_styles=favorite_styles,
            favorite_colors=favorite_colors,
            avoided_styles=avoided_styles,
            avoided_colors=avoided_colors,
            style_rankings=rankings,
        )

    @staticmethod
    def _build_style_rankings(
        *,
        requested_style: str | None,
        favorite_styles: list[str],
        learned_styles: list[str],
    ) -> list[StylePreferenceScore]:
        rankings: list[StylePreferenceScore] = []
        if requested_style:
            rankings.append(
                StylePreferenceScore(
                    style_id=WardrobeContextBuilder._normalize_style_id(requested_style) or requested_style,
                    score=1.0,
                    source="requested",
                )
            )
        for index, style_id in enumerate(learned_styles):
            normalized = WardrobeContextBuilder._normalize_style_id(style_id) or style_id
            if any(entry.style_id == normalized for entry in rankings):
                continue
            rankings.append(
                StylePreferenceScore(
                    style_id=normalized,
                    score=max(0.4, 0.8 - index * 0.1),
                    source="learned",
                )
            )
        for index, style_id in enumerate(favorite_styles):
            normalized = WardrobeContextBuilder._normalize_style_id(style_id) or style_id
            if any(entry.style_id == normalized for entry in rankings):
                continue
            rankings.append(
                StylePreferenceScore(
                    style_id=normalized,
                    score=max(0.3, 0.6 - index * 0.1),
                    source="stored",
                )
            )
        return rankings

    def _category_breakdown(self, user_id: UUID) -> list[CategoryCount]:
        return [
            CategoryCount(category=record.category, count=record.count)
            for record in self._clothing_item_repository.get_category_counts_by_user(user_id)
        ]

    def _color_distribution(self, user_id: UUID) -> list[ColorCount]:
        return [
            ColorCount(color=record.color, count=record.count)
            for record in self._clothing_item_repository.get_color_counts_by_user(user_id)
        ]

    def _season_distribution(self, user_id: UUID) -> list[SeasonCount]:
        return [
            SeasonCount(season=record.season, count=record.count)
            for record in self._clothing_item_repository.get_season_counts_by_user(user_id)
        ]

    @staticmethod
    def _underrepresented_categories(category_breakdown: list[CategoryCount]) -> list[str]:
        if not category_breakdown:
            return []
        average = sum(entry.count for entry in category_breakdown) / len(category_breakdown)
        threshold = max(1.0, average * 0.5)
        return [
            entry.category
            for entry in category_breakdown
            if entry.count < threshold
        ]

    def _select_style_knowledge(
        self,
        context: WardrobeContext,
        request: WardrobeContextRequest,
    ) -> StyleKnowledgeContext:
        provider = self._style_knowledge_provider
        profile_ids = {
            ranking.style_id
            for ranking in context.user_preferences.style_rankings
        }
        profiles = [
            profile
            for profile_id in profile_ids
            if (profile := provider.get_style_profile(profile_id)) is not None
        ]

        colors = self._collect_relevant_colors(context, request)
        harmonies = self._select_color_harmonies(provider.get_color_harmonies(), colors)

        dress_codes = provider.get_dress_codes()
        if request.requested_occasion:
            occasion = request.requested_occasion.strip().lower()
            dress_codes = [
                code
                for code in dress_codes
                if occasion in code.name.lower() or occasion in code.id.lower()
            ] or dress_codes[:1]

        seasonal_rules = provider.get_seasonal_rules()
        if request.requested_season:
            season = request.requested_season.strip().lower()
            seasonal_rules = [
                rule
                for rule in seasonal_rules
                if season in rule.name.lower() or season in rule.id.lower()
            ] or seasonal_rules[:1]

        outfit_rules = provider.get_outfit_composition_rules()
        compatibility_rules = provider.get_compatibility_rules()
        return StyleKnowledgeContext(
            style_profiles=profiles,
            color_harmonies=harmonies,
            outfit_rules=outfit_rules,
            dress_codes=dress_codes[:3],
            seasonal_rules=seasonal_rules[:2],
        )

    def _select_minimal_style_knowledge(
        self,
        request: WardrobeContextRequest,
    ) -> StyleKnowledgeContext:
        provider = self._style_knowledge_provider
        profile = (
            provider.get_style_profile(request.requested_style)
            if request.requested_style
            else None
        )
        profiles = [profile] if profile is not None else []
        colors: set[str] = set()
        if request.item_evaluation_metadata is not None:
            colors.add(request.item_evaluation_metadata.color.lower())
        harmonies = self._select_color_harmonies(provider.get_color_harmonies(), colors)
        return StyleKnowledgeContext(
            style_profiles=profiles,
            color_harmonies=harmonies,
        )

    @staticmethod
    def _select_color_harmonies(
        harmonies: list[ColorHarmonyGroup],
        colors: set[str],
    ) -> list[ColorHarmonyGroup]:
        if not colors:
            return harmonies[:2]
        selected = [
            harmony
            for harmony in harmonies
            if any(color in {entry.lower() for entry in harmony.colors} for color in colors)
            or any(
                any(pair_color.lower() in colors for pair_color in pairing)
                for pairing in harmony.pairings
            )
        ]
        return selected or harmonies[:2]

    @staticmethod
    def _collect_relevant_colors(
        context: WardrobeContext,
        request: WardrobeContextRequest,
    ) -> set[str]:
        colors: set[str] = set()
        for item in context.wardrobe_items:
            if item.color:
                colors.add(item.color.lower())
        if request.item_evaluation_metadata is not None:
            colors.add(request.item_evaluation_metadata.color.lower())
        for color in context.user_preferences.favorite_colors:
            colors.add(color.lower())
        return colors

    def _filter_relevant_items(
        self,
        items: list[ClothingItem],
        request: WardrobeContextRequest,
        *,
        limit: int,
    ) -> list[WardrobeItemContext]:
        scored: list[tuple[int, ClothingItem]] = []
        requested_style = self._normalize_style_id(request.requested_style)
        for item in items:
            score = 0
            if item.is_favorite:
                score += 3
            if request.requested_season and item.season and item.season.lower() == request.requested_season.lower():
                score += 2
            if request.requested_occasion and item.occasion and item.occasion.lower() == request.requested_occasion.lower():
                score += 2
            if requested_style and self._item_matches_style(item, requested_style):
                score += 2
            scored.append((score, item))

        scored.sort(key=lambda entry: (-entry[0], str(entry[1].id)))
        return self._map_items([item for _, item in scored[:limit]], locale=request.locale)

    def _filter_relevant_items_balanced(
        self,
        items: list[ClothingItem],
        request: WardrobeContextRequest,
        *,
        limit: int,
    ) -> list[WardrobeItemContext]:
        """Keep category coverage so dresses and shoes are not dropped before engine scoring."""
        from collections import defaultdict

        bucket_quotas = {
            "dress": 8,
            "top": 8,
            "bottom": 8,
            "shoe": 8,
            "outer": 4,
            "other": 2,
        }
        scored: list[tuple[int, ClothingItem]] = []
        requested_style = self._normalize_style_id(request.requested_style)
        for item in items:
            score = 0
            if item.is_favorite:
                score += 3
            if request.requested_season:
                if item.season and request.requested_season.lower() in item.season.lower():
                    score += 2
                elif not item.season:
                    score += 1
            if request.requested_occasion:
                if item.occasion and request.requested_occasion.lower() in item.occasion.lower():
                    score += 2
                elif not item.occasion:
                    score += 1
            if requested_style and self._item_matches_style(item, requested_style):
                score += 2
            scored.append((score, item))

        scored.sort(key=lambda entry: (-entry[0], str(entry[1].id)))
        by_bucket: dict[str, list[ClothingItem]] = defaultdict(list)
        for _, item in scored:
            bucket = category_bucket(item.category.name, item.name)
            by_bucket[bucket].append(item)

        selected: list[ClothingItem] = []
        selected_ids: set[UUID] = set()
        for bucket, quota in bucket_quotas.items():
            for item in by_bucket.get(bucket, [])[:quota]:
                if item.id in selected_ids:
                    continue
                selected.append(item)
                selected_ids.add(item.id)

        for _, item in scored:
            if len(selected) >= limit:
                break
            if item.id in selected_ids:
                continue
            selected.append(item)
            selected_ids.add(item.id)

        shoe_items = by_bucket.get("shoe", [])
        if shoe_items and not any(
            category_bucket(item.category.name, item.name) == "shoe" for item in selected
        ):
            if len(selected) >= limit and selected:
                selected.pop()
            selected.append(shoe_items[0])
            selected_ids.add(shoe_items[0].id)

        return self._map_items(selected[:limit], locale=request.locale)

    def _filter_compatible_items(
        self,
        items: list[ClothingItem],
        request: WardrobeContextRequest,
        *,
        limit: int,
    ) -> list[WardrobeItemContext]:
        metadata = request.item_evaluation_metadata
        if metadata is None:
            return self._map_items(items[:limit], locale=request.locale)

        scored: list[tuple[int, ClothingItem]] = []
        for item in items:
            score = 0
            if item.color and item.color.lower() == metadata.color.lower():
                score += 1
            if metadata.season and item.season and item.season.lower() == metadata.season.lower():
                score += 2
            if metadata.occasion and item.occasion and item.occasion.lower() == metadata.occasion.lower():
                score += 2
            if metadata.category and item.category.name.lower() == metadata.category.lower():
                score += 1
            scored.append((score, item))

        scored.sort(key=lambda entry: (-entry[0], str(entry[1].id)))
        return self._map_items([item for _, item in scored[:limit]], locale=request.locale)

    def ensure_all_footwear_in_context(
        self,
        context: WardrobeContext,
        user_id: UUID,
    ) -> WardrobeContext:
        """Deprecated: prefer OutfitWardrobeProvider for engine wardrobe access.

        Kept for backward compatibility when the wardrobe index provider is unavailable.
        """
        return self._merge_owned_items_for_buckets(
            context,
            user_id=user_id,
            buckets={"shoe"},
            merge_all=True,
        )

    def ensure_outfit_engine_coverage(
        self,
        context: WardrobeContext,
        user_id: UUID,
        *,
        require_complete_outfit: bool = False,
    ) -> WardrobeContext:
        """Deprecated: prefer OutfitWardrobeProvider for engine wardrobe access.

        Kept for backward compatibility when the wardrobe index provider is unavailable.
        """
        buckets = {"top", "bottom", "dress"}
        context = self._merge_owned_items_for_buckets(
            context,
            user_id=user_id,
            buckets=buckets,
            merge_all=False,
        )
        if require_complete_outfit:
            context = self._merge_owned_items_for_buckets(
                context,
                user_id=user_id,
                buckets={"shoe"},
                merge_all=True,
            )
        return context

    def _merge_owned_items_for_buckets(
        self,
        context: WardrobeContext,
        *,
        user_id: UUID,
        buckets: set[str],
        merge_all: bool,
    ) -> WardrobeContext:
        """Merge owned items from selected engine buckets into wardrobe_items."""
        existing_ids = {item.id for item in context.wardrobe_items}
        present_buckets = {
            category_bucket(item.category, item.name)
            for item in context.wardrobe_items
        }
        all_items = [
            item
            for item in self._clothing_item_repository.list_context_items_by_user(
                user_id,
                limit=500,
            )
            if item.analysis_status == "confirmed"
        ]
        extra: list[ClothingItem] = []
        seen_buckets: set[str] = set()
        for item in all_items:
            if item.id in existing_ids:
                continue
            bucket = category_bucket(item.category.name, item.name)
            if bucket not in buckets:
                continue
            if merge_all:
                extra.append(item)
                continue
            if bucket in present_buckets or bucket in seen_buckets:
                continue
            extra.append(item)
            seen_buckets.add(bucket)

        if not extra:
            return context
        context.wardrobe_items = [
            *context.wardrobe_items,
            *self._map_items(extra),
        ]
        return context

    @staticmethod
    def _item_matches_style(item: ClothingItem, style_id: str) -> bool:
        tags = item.tags or []
        normalized_tags = {str(tag).lower().replace(" ", "_") for tag in tags}
        return style_id in normalized_tags

    @staticmethod
    def _map_items(
        items: list[ClothingItem],
        *,
        locale: str | None = None,
    ) -> list[WardrobeItemContext]:
        return map_clothing_items(items, locale=locale)

    @staticmethod
    def _map_outfits(outfits: list[Outfit]) -> list[OutfitContext]:
        mapped: list[OutfitContext] = []
        for outfit in outfits:
            item_ids = [
                link.clothing_item_id
                for link in sorted(outfit.outfit_items, key=lambda entry: entry.sort_order)
            ]
            mapped.append(
                OutfitContext(
                    id=outfit.id,
                    name=outfit.name,
                    season=outfit.season,
                    occasion=outfit.occasion,
                    is_favorite=outfit.is_favorite,
                    item_ids=item_ids,
                )
            )
        return mapped

    @staticmethod
    def _normalize_list(value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(entry) for entry in value if str(entry).strip()]

    @staticmethod
    def _normalize_style_id(value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower().replace(" ", "_")
        return normalized or None
