"""FastAPI dependency injection helpers."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from pathlib import Path

from app.config.settings import settings
from app.core.exceptions import InactiveUserError, InvalidTokenError, TermsNotAcceptedError
from app.core.security import decode_access_token
from app.database.database import get_db
from app.models.user import User
from app.repositories.calendar_entry_repository import CalendarEntryRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.event_repository import EventRepository
from app.repositories.invite_repository import InviteRepository
from app.repositories.outfit_repository import OutfitRepository
from app.repositories.user_repository import UserRepository
from app.ai.cache.wardrobe_context_cache import WardrobeContextCache
from app.ai.cache.wardrobe_version import WardrobeVersionService
from app.ai.wardrobe_index.cache import WardrobeIndexCache
from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider
from app.ai.gateway.ollama_gateway import OllamaGateway, build_ollama_gateway
from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.rag.embedding_service import OllamaEmbeddingService, build_ollama_embedding_service
from app.ai.rag.retriever import KnowledgeRetriever
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.fashion_knowledge.registry import get_fashion_knowledge_registry
from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_reasoning.agent import AdeleFashionReasoningAgent
from app.ai.intelligence.engine import FashionIntelligenceEngine
from app.ai.prompts.examples.library import FewShotExampleSelector
from app.ai.prompts.registry import PromptRegistry
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.services.adelle_service import AdelleService, AdelleServiceConfig
from app.ai.services.conversation_service import ConversationService
from app.ai.services.intent_detector import RuleBasedIntentDetector
from app.ai.services.learned_preferences_provider import LearnedPreferencesProvider
from app.ai.preference_learning.service import PreferenceLearningService
from app.ai.services.preference_learning_provider import RepositoryPreferenceLearningProvider
from app.ai.services.prompt_builder import PromptBuilder
from app.ai.services.response_enricher import ResponseEnricher
from app.ai.services.response_validator import ResponseValidator
from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder
from app.ai.style_knowledge.provider import StyleKnowledgeProvider, get_style_knowledge_provider
from app.services.auth_service import AuthService
from app.services.calendar_entry_service import CalendarEntryService
from app.services.calendar_event_service import CalendarEventService
from app.services.category_service import CategoryService
from app.services.clothing_item_service import ClothingItemService
from app.services.garment_analysis_queue import get_garment_analysis_queue
from app.services.event_store_service import EventStoreService
from app.services.outfit_service import OutfitService
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.replay import ProjectionReplayService
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.handlers.analytics_query_handler import GetDashboardAnalyticsQueryHandler
from app.cqrs.registration import build_command_dispatcher, build_query_dispatcher

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api_v1_prefix}/auth/login",
    auto_error=True,
)


def get_user_repository(
    db: Annotated[Session, Depends(get_db)],
) -> UserRepository:
    """Provide a user repository bound to the current database session."""
    return UserRepository(db)


def get_event_repository(
    db: Annotated[Session, Depends(get_db)],
) -> EventRepository:
    """Provide an event repository bound to the current database session."""
    return EventRepository(db)


def get_event_store_service(
    db: Annotated[Session, Depends(get_db)],
    event_repository: Annotated[EventRepository, Depends(get_event_repository)],
) -> EventStoreService:
    """Provide the event store with clothing/outfit projections."""
    return EventStoreService(
        event_repository,
        clothing_projection=ClothingItemProjection(db),
        outfit_projection=OutfitProjection(db),
    )


def get_projection_replay_service(
    db: Annotated[Session, Depends(get_db)],
    event_repository: Annotated[EventRepository, Depends(get_event_repository)],
    event_store: Annotated[EventStoreService, Depends(get_event_store_service)],
) -> ProjectionReplayService:
    """Provide a service that rebuilds read models from the event store."""
    return ProjectionReplayService(
        session=db,
        event_store=event_store,
        event_repository=event_repository,
        clothing_projection=ClothingItemProjection(db),
        outfit_projection=OutfitProjection(db),
    )


def get_invite_repository(
    db: Annotated[Session, Depends(get_db)],
) -> InviteRepository:
    """Provide an invite repository bound to the current database session."""
    return InviteRepository(db)


def get_auth_service(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    event_store: Annotated[EventStoreService, Depends(get_event_store_service)],
    invite_repository: Annotated[InviteRepository, Depends(get_invite_repository)],
) -> AuthService:
    """Provide an authentication service instance."""
    return AuthService(user_repository, event_store, invite_repository)


def get_calendar_event_repository(
    db: Annotated[Session, Depends(get_db)],
) -> CalendarEventRepository:
    """Provide a calendar event repository bound to the current database session."""
    return CalendarEventRepository(db)


def get_category_repository(
    db: Annotated[Session, Depends(get_db)],
) -> CategoryRepository:
    """Provide a category repository bound to the current database session."""
    return CategoryRepository(db)


def get_clothing_item_repository(
    db: Annotated[Session, Depends(get_db)],
) -> ClothingItemRepository:
    """Provide a clothing item repository bound to the current database session."""
    return ClothingItemRepository(db)


def get_outfit_repository(
    db: Annotated[Session, Depends(get_db)],
) -> OutfitRepository:
    """Provide an outfit repository bound to the current database session."""
    return OutfitRepository(db)


def get_conversation_repository(
    db: Annotated[Session, Depends(get_db)],
) -> ConversationRepository:
    """Provide a conversation repository bound to the current database session."""
    return ConversationRepository(db)


def get_category_service(
    category_repository: Annotated[
        CategoryRepository,
        Depends(get_category_repository),
    ],
) -> CategoryService:
    """Provide a category service instance."""
    return CategoryService(category_repository)


def get_ollama_gateway() -> OllamaGateway:
    """Provide an Ollama gateway configured from application settings."""
    return build_ollama_gateway(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
        lock_wait_timeout_seconds=settings.ollama_lock_wait_timeout_seconds,
        num_ctx=settings.ollama_num_ctx,
        keep_alive=settings.ollama_keep_alive,
    )


def get_clothing_item_service(
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    category_repository: Annotated[
        CategoryRepository,
        Depends(get_category_repository),
    ],
    ollama_gateway: Annotated[OllamaGateway, Depends(get_ollama_gateway)],
    event_store: Annotated[EventStoreService, Depends(get_event_store_service)],
) -> ClothingItemService:
    """Provide a clothing item service instance."""
    from app.ai.garment_analysis.analyzer import GarmentAnalyzer
    from app.ai.providers.factory import build_vision_provider

    vision = build_vision_provider(settings, ollama_gateway)
    return ClothingItemService(
        clothing_item_repository,
        category_repository,
        garment_analyzer=GarmentAnalyzer(
            llm_gateway=ollama_gateway,
            vision_model=settings.ollama_vision_model or None,
            vision_provider=vision,
        ),
        event_store=event_store,
        analysis_queue=get_garment_analysis_queue(),
    )


def get_calendar_event_service(
    calendar_event_repository: Annotated[
        CalendarEventRepository,
        Depends(get_calendar_event_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
) -> CalendarEventService:
    """Provide a calendar event service instance."""
    return CalendarEventService(calendar_event_repository, outfit_repository)


def get_calendar_entry_repository(
    db: Annotated[Session, Depends(get_db)],
) -> CalendarEntryRepository:
    """Provide a calendar entry repository bound to the current database session."""
    return CalendarEntryRepository(db)


def get_calendar_entry_service(
    calendar_entry_repository: Annotated[
        CalendarEntryRepository,
        Depends(get_calendar_entry_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
) -> CalendarEntryService:
    """Provide a calendar entry service instance."""
    return CalendarEntryService(calendar_entry_repository, outfit_repository)


def get_outfit_service(
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    event_store: Annotated[EventStoreService, Depends(get_event_store_service)],
) -> OutfitService:
    """Provide an outfit service instance."""
    return OutfitService(outfit_repository, clothing_item_repository, event_store)


def get_conversation_service(
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    event_store: Annotated[EventStoreService, Depends(get_event_store_service)],
) -> ConversationService:
    """Provide a conversation service instance."""
    return ConversationService(conversation_repository, event_store)


def get_style_knowledge_provider_dependency() -> StyleKnowledgeProvider:
    """Provide the cached application fashion knowledge provider."""
    return get_style_knowledge_provider()


def get_ollama_embedding_service() -> OllamaEmbeddingService:
    """Provide an Ollama embedding service configured from application settings."""
    return build_ollama_embedding_service(
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )


_vector_store: LocalVectorStore | None = None
_wardrobe_context_cache: WardrobeContextCache | None = None
_wardrobe_index_cache: WardrobeIndexCache | None = None
_knowledge_document_ingester: KnowledgeDocumentIngester | None = None


def get_wardrobe_context_cache() -> WardrobeContextCache:
    """Provide the shared in-memory wardrobe context cache."""
    global _wardrobe_context_cache
    if _wardrobe_context_cache is None:
        _wardrobe_context_cache = WardrobeContextCache()
    return _wardrobe_context_cache


def get_wardrobe_index_cache() -> WardrobeIndexCache:
    """Provide the shared in-memory wardrobe index cache."""
    global _wardrobe_index_cache
    if _wardrobe_index_cache is None:
        _wardrobe_index_cache = WardrobeIndexCache()
    return _wardrobe_index_cache


def get_vector_store() -> LocalVectorStore:
    """Provide the shared local vector store."""
    global _vector_store
    if _vector_store is None:
        _vector_store = LocalVectorStore(
            storage_path=Path(settings.rag_vector_store_path),
        )
    return _vector_store


def get_knowledge_document_ingester(
    embedding_service: Annotated[
        OllamaEmbeddingService,
        Depends(get_ollama_embedding_service),
    ],
    vector_store: Annotated[LocalVectorStore, Depends(get_vector_store)],
) -> KnowledgeDocumentIngester:
    """Provide the shared fashion knowledge document ingester."""
    global _knowledge_document_ingester
    if _knowledge_document_ingester is None:
        _knowledge_document_ingester = KnowledgeDocumentIngester(
            style_knowledge_provider=get_style_knowledge_provider(),
            embedding_service=embedding_service,
            vector_store=vector_store,
        )
    return _knowledge_document_ingester


def get_knowledge_retriever(
    embedding_service: Annotated[
        OllamaEmbeddingService,
        Depends(get_ollama_embedding_service),
    ],
    vector_store: Annotated[LocalVectorStore, Depends(get_vector_store)],
    document_ingester: Annotated[
        KnowledgeDocumentIngester,
        Depends(get_knowledge_document_ingester),
    ],
) -> KnowledgeRetriever:
    """Provide the semantic knowledge retriever."""
    return KnowledgeRetriever(
        embedding_service=embedding_service,
        vector_store=vector_store,
        document_ingester=document_ingester,
        default_top_k=settings.rag_top_k,
    )


def get_preference_learning_service() -> PreferenceLearningService:
    """Provide the deterministic preference learning service."""
    return PreferenceLearningService()


def get_learned_preferences_provider(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    preference_learning_service: Annotated[
        PreferenceLearningService,
        Depends(get_preference_learning_service),
    ],
) -> RepositoryPreferenceLearningProvider:
    """Provide learned preferences derived from wardrobe and conversation behaviour."""
    return RepositoryPreferenceLearningProvider(
        preference_service=preference_learning_service,
        user_repository=user_repository,
        clothing_item_repository=clothing_item_repository,
        outfit_repository=outfit_repository,
        conversation_repository=conversation_repository,
    )


def get_wardrobe_context_builder(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    learned_preferences_provider: Annotated[
        RepositoryPreferenceLearningProvider,
        Depends(get_learned_preferences_provider),
    ],
    calendar_event_service: Annotated[
        CalendarEventService,
        Depends(get_calendar_event_service),
    ],
) -> WardrobeContextBuilder:
    """Provide a wardrobe context builder for Adèle."""
    return WardrobeContextBuilder(
        user_repository=user_repository,
        clothing_item_repository=clothing_item_repository,
        outfit_repository=outfit_repository,
        conversation_repository=conversation_repository,
        style_knowledge_provider=get_style_knowledge_provider(),
        learned_preferences_provider=learned_preferences_provider,
        wardrobe_context_cache=get_wardrobe_context_cache(),
        wardrobe_version_service=WardrobeVersionService(
            clothing_item_repository=clothing_item_repository,
            outfit_repository=outfit_repository,
        ),
        calendar_event_service=calendar_event_service,
    )


def get_prompt_registry() -> PromptRegistry:
    """Provide the Adèle prompt registry."""
    return PromptRegistry()


def get_prompt_builder(
    prompt_registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
) -> PromptBuilder:
    """Provide the Adèle prompt builder."""
    return PromptBuilder(prompt_registry)


def get_response_validator() -> ResponseValidator:
    """Provide the Adèle response validator."""
    return ResponseValidator()


def get_response_enricher() -> ResponseEnricher:
    """Provide the Adèle response enricher."""
    return ResponseEnricher()


def get_outfit_fashion_intelligence_engine() -> OutfitFashionIntelligenceEngine:
    """Provide the hybrid outfit fashion intelligence engine."""
    return OutfitFashionIntelligenceEngine()


def get_fashion_reasoning_agent(
    ollama_gateway: Annotated[OllamaGateway, Depends(get_ollama_gateway)],
) -> AdeleFashionReasoningAgent:
    """Provide the Adèle fashion reasoning agent."""
    return AdeleFashionReasoningAgent(
        llm_gateway=ollama_gateway,
        knowledge_registry=get_fashion_knowledge_registry(),
    )


def get_fashion_intelligence_engine(
    style_knowledge_provider: Annotated[
        StyleKnowledgeProvider,
        Depends(get_style_knowledge_provider_dependency),
    ],
) -> FashionIntelligenceEngine:
    """Provide the deterministic fashion intelligence engine."""
    return FashionIntelligenceEngine(style_knowledge_provider)


def get_few_shot_example_selector() -> FewShotExampleSelector:
    """Provide the few-shot example selector."""
    return FewShotExampleSelector()


def get_outfit_candidate_engine() -> RuleBasedOutfitCandidateEngine:
    """Provide the rule-based outfit candidate engine."""
    return RuleBasedOutfitCandidateEngine()


def get_outfit_wardrobe_provider(
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
) -> CachedOutfitWardrobeProvider:
    """Provide the complete wardrobe index for outfit generation."""
    return CachedOutfitWardrobeProvider(
        clothing_item_repository=clothing_item_repository,
        wardrobe_version_service=WardrobeVersionService(
            clothing_item_repository=clothing_item_repository,
            outfit_repository=outfit_repository,
        ),
        wardrobe_index_cache=get_wardrobe_index_cache(),
    )


def get_adelle_service(
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    wardrobe_context_builder: Annotated[
        WardrobeContextBuilder,
        Depends(get_wardrobe_context_builder),
    ],
    prompt_builder: Annotated[PromptBuilder, Depends(get_prompt_builder)],
    response_validator: Annotated[ResponseValidator, Depends(get_response_validator)],
    response_enricher: Annotated[ResponseEnricher, Depends(get_response_enricher)],
    llm_gateway: Annotated[OllamaGateway, Depends(get_ollama_gateway)],
    prompt_registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
    knowledge_retriever: Annotated[KnowledgeRetriever, Depends(get_knowledge_retriever)],
    fashion_intelligence_engine: Annotated[
        FashionIntelligenceEngine,
        Depends(get_fashion_intelligence_engine),
    ],
    few_shot_selector: Annotated[
        FewShotExampleSelector,
        Depends(get_few_shot_example_selector),
    ],
    outfit_candidate_engine: Annotated[
        RuleBasedOutfitCandidateEngine,
        Depends(get_outfit_candidate_engine),
    ],
    fashion_reasoning_agent: Annotated[
        AdeleFashionReasoningAgent,
        Depends(get_fashion_reasoning_agent),
    ],
    outfit_fashion_intelligence_engine: Annotated[
        OutfitFashionIntelligenceEngine,
        Depends(get_outfit_fashion_intelligence_engine),
    ],
    outfit_wardrobe_provider: Annotated[
        CachedOutfitWardrobeProvider,
        Depends(get_outfit_wardrobe_provider),
    ],
    outfit_service: Annotated[OutfitService, Depends(get_outfit_service)],
) -> AdelleService:
    """Provide the Adelle orchestration service."""
    from app.ai.providers.factory import build_fashion_fallback, build_fashion_provider
    from app.ai.providers.fashion_ollama import OllamaFashionProvider
    from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
    from app.ai.recommendation.outfit_planner import OutfitPlanner

    planner = None
    choice = (settings.fashion_reasoning_provider or "deterministic").strip().lower()
    if choice in {"", "deterministic"} and llm_gateway is not None:
        planner = OutfitPlanner(
            OllamaFashionProvider(llm_gateway, model=settings.ollama_model),
            fallback_provider=DeterministicFashionProvider(),
        )
    elif choice not in {"", "deterministic"}:
        planner = OutfitPlanner(
            build_fashion_provider(settings, llm_gateway),
            fallback_provider=build_fashion_fallback(settings),
        )
    return AdelleService(
        conversation_repository=conversation_repository,
        intent_detector=RuleBasedIntentDetector(),
        wardrobe_context_builder=wardrobe_context_builder,
        knowledge_retriever=knowledge_retriever,
        prompt_builder=prompt_builder,
        response_validator=response_validator,
        response_enricher=response_enricher,
        llm_gateway=llm_gateway,
        prompt_registry=prompt_registry,
        config=AdelleServiceConfig(
            temperature=settings.adelle_temperature,
            max_conversation_messages=settings.adelle_max_conversation_messages,
            model_name=settings.ollama_model,
            rag_top_k=settings.rag_top_k,
            rag_top_k_outfit=settings.rag_top_k_outfit,
            max_output_tokens=settings.adelle_max_output_tokens,
            fashion_reasoning_llm_final_pass=settings.fashion_reasoning_llm_final_pass,
            fashion_reasoning_top_k=settings.fashion_reasoning_top_k,
        ),
        fashion_intelligence_engine=fashion_intelligence_engine,
        few_shot_selector=few_shot_selector,
        outfit_candidate_engine=outfit_candidate_engine,
        fashion_reasoning_agent=fashion_reasoning_agent,
        outfit_fashion_intelligence_engine=outfit_fashion_intelligence_engine,
        outfit_wardrobe_provider=outfit_wardrobe_provider,
        outfit_service=outfit_service,
        outfit_planner=planner,
    )


def get_command_dispatcher(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    category_service: Annotated[CategoryService, Depends(get_category_service)],
    clothing_item_service: Annotated[ClothingItemService, Depends(get_clothing_item_service)],
    outfit_service: Annotated[OutfitService, Depends(get_outfit_service)],
    calendar_event_service: Annotated[
        CalendarEventService,
        Depends(get_calendar_event_service),
    ],
    calendar_entry_service: Annotated[
        CalendarEntryService,
        Depends(get_calendar_entry_service),
    ],
    conversation_service: Annotated[
        ConversationService,
        Depends(get_conversation_service),
    ],
    adelle_service: Annotated[AdelleService, Depends(get_adelle_service)],
) -> CommandDispatcher:
    """Provide the CQRS command dispatcher with all domain handlers registered."""
    return build_command_dispatcher(
        auth_service=auth_service,
        category_service=category_service,
        clothing_item_service=clothing_item_service,
        outfit_service=outfit_service,
        calendar_event_service=calendar_event_service,
        calendar_entry_service=calendar_entry_service,
        conversation_service=conversation_service,
        adelle_service=adelle_service,
    )


def get_query_dispatcher(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    category_service: Annotated[CategoryService, Depends(get_category_service)],
    clothing_item_service: Annotated[ClothingItemService, Depends(get_clothing_item_service)],
    outfit_service: Annotated[OutfitService, Depends(get_outfit_service)],
    calendar_event_service: Annotated[
        CalendarEventService,
        Depends(get_calendar_event_service),
    ],
    calendar_entry_service: Annotated[
        CalendarEntryService,
        Depends(get_calendar_entry_service),
    ],
    conversation_service: Annotated[
        ConversationService,
        Depends(get_conversation_service),
    ],
    wardrobe_provider: Annotated[CachedOutfitWardrobeProvider, Depends(get_outfit_wardrobe_provider)],
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    outfit_repository: Annotated[OutfitRepository, Depends(get_outfit_repository)],
) -> QueryDispatcher:
    """Provide the CQRS query dispatcher with all domain handlers registered."""
    return build_query_dispatcher(
        auth_service=auth_service,
        category_service=category_service,
        clothing_item_service=clothing_item_service,
        outfit_service=outfit_service,
        calendar_event_service=calendar_event_service,
        calendar_entry_service=calendar_entry_service,
        conversation_service=conversation_service,
        get_dashboard_analytics_handler=GetDashboardAnalyticsQueryHandler(
            wardrobe_provider,
            clothing_item_repository,
            outfit_repository,
        ),
    )


def get_current_user(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
) -> User:
    """Resolve and return the authenticated user from a JWT access token."""
    try:
        payload = decode_access_token(token)
        user_id = UUID(payload["sub"])
    except (ValueError, TypeError) as exc:
        raise InvalidTokenError() from exc

    user = user_repository.get_by_id(user_id)
    if user is None:
        raise InvalidTokenError()

    if not user.is_active:
        raise InactiveUserError()

    # An interrupted erasure may only be resumed through the delete endpoint.
    # All other authenticated work must fail closed across workers.
    deleting = (request.method == "DELETE"
                and request.url.path == f"{settings.api_v1_prefix}/auth/me")
    if not deleting:
        from app.ai.cache.account_erasure import require_snapshot_access
        require_snapshot_access(user_id)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_terms_accepted(current_user: CurrentUser) -> User:
    """Block product routes until the account has accepted the terms."""
    if current_user.terms_accepted_at is None:
        raise TermsNotAcceptedError()
    return current_user
