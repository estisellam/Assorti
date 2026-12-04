"""Wire all CQRS command and query handlers onto the dispatchers."""

from __future__ import annotations

from app.ai.services.adelle_service import AdelleService
from app.ai.services.conversation_service import ConversationService
from app.cqrs.commands.auth import (
    AcceptTermsCommand,
    ChangePasswordCommand,
    CreateInviteCommand,
    DeleteAccountCommand,
    DeleteAvatarCommand,
    LoginUserCommand,
    RegisterUserCommand,
    RegisterWithInviteCommand,
    UpdateProfileCommand,
    UpdateStylePreferencesCommand,
    UploadAvatarCommand,
)
from app.cqrs.commands.batch_upload import (
    SaveBatchUploadCommand,
    StartBatchUploadCommand,
)
from app.cqrs.commands.calendar import (
    CreateCalendarEventCommand,
    DeleteCalendarEventCommand,
    UpdateCalendarEventCommand,
)
from app.cqrs.commands.calendar_entry import (
    AssignCalendarEntryCommand,
    ClearCalendarEntryCommand,
)
from app.cqrs.commands.category import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from app.cqrs.commands.clothing import (
    CreateClothingCommand,
    DeleteClothingCommand,
    ReanalyzeClothingCommand,
    RemoveClothingImageCommand,
    ToggleFavoriteCommand,
    UpdateClothingCommand,
    UpdateClothingFashionMetadataCommand,
    UpdateClothingImageCropCommand,
    UploadClothingImageCommand,
)
from app.cqrs.commands.conversation import (
    CreateConversationCommand,
    DeleteConversationCommand,
    RenameConversationCommand,
    SendMessageCommand,
    StreamMessageCommand,
)
from app.cqrs.commands.outfit import (
    AddOutfitItemCommand,
    CreateOutfitCommand,
    DeleteOutfitCommand,
    RemoveOutfitItemCommand,
    ToggleFavoriteOutfitCommand,
    UpdateOutfitCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.handlers.analytics_query_handler import GetDashboardAnalyticsQueryHandler
from app.cqrs.handlers.auth_command_handler import (
    AcceptTermsCommandHandler,
    ChangePasswordCommandHandler,
    CreateInviteCommandHandler,
    DeleteAccountCommandHandler,
    DeleteAvatarCommandHandler,
    LoginUserCommandHandler,
    RegisterUserCommandHandler,
    RegisterWithInviteCommandHandler,
    UpdateProfileCommandHandler,
    UpdateStylePreferencesCommandHandler,
    UploadAvatarCommandHandler,
)
from app.cqrs.handlers.auth_query_handler import GetCurrentUserQueryHandler
from app.cqrs.handlers.batch_upload_command_handler import (
    SaveBatchUploadCommandHandler,
    StartBatchUploadCommandHandler,
)
from app.cqrs.handlers.batch_upload_query_handler import GetBatchUploadQueryHandler
from app.cqrs.handlers.calendar_command_handler import (
    CreateCalendarEventCommandHandler,
    DeleteCalendarEventCommandHandler,
    UpdateCalendarEventCommandHandler,
)
from app.cqrs.handlers.calendar_entry_command_handler import (
    AssignCalendarEntryCommandHandler,
    ClearCalendarEntryCommandHandler,
)
from app.cqrs.handlers.calendar_entry_query_handler import (
    GetCalendarEntriesQueryHandler,
)
from app.cqrs.handlers.calendar_query_handler import (
    GetCalendarEventQueryHandler,
    GetCalendarEventsQueryHandler,
)
from app.cqrs.handlers.category_command_handler import (
    CreateCategoryCommandHandler,
    DeleteCategoryCommandHandler,
    UpdateCategoryCommandHandler,
)
from app.cqrs.handlers.category_query_handler import (
    GetCategoriesQueryHandler,
    GetCategoryQueryHandler,
)
from app.cqrs.handlers.clothing_command_handler import (
    CreateClothingCommandHandler,
    DeleteClothingCommandHandler,
    ReanalyzeClothingCommandHandler,
    RemoveClothingImageCommandHandler,
    ToggleFavoriteCommandHandler,
    UpdateClothingCommandHandler,
    UpdateClothingFashionMetadataCommandHandler,
    UpdateClothingImageCropCommandHandler,
    UploadClothingImageCommandHandler,
)
from app.cqrs.handlers.clothing_query_handler import (
    GetClothingQueryHandler,
    GetWardrobeQueryHandler,
    SearchClothingQueryHandler,
)
from app.cqrs.handlers.conversation_command_handler import (
    CreateConversationCommandHandler,
    DeleteConversationCommandHandler,
    RenameConversationCommandHandler,
    SendMessageCommandHandler,
    StreamMessageCommandHandler,
)
from app.cqrs.handlers.conversation_query_handler import (
    GetConversationQueryHandler,
    ListConversationsQueryHandler,
)
from app.cqrs.handlers.outfit_command_handler import (
    AddOutfitItemCommandHandler,
    CreateOutfitCommandHandler,
    DeleteOutfitCommandHandler,
    RemoveOutfitItemCommandHandler,
    ToggleFavoriteOutfitCommandHandler,
    UpdateOutfitCommandHandler,
)
from app.cqrs.handlers.outfit_query_handler import (
    GetOutfitItemsQueryHandler,
    GetOutfitQueryHandler,
    GetOutfitsQueryHandler,
)
from app.cqrs.queries.analytics import GetDashboardAnalyticsQuery
from app.cqrs.queries.auth import GetCurrentUserQuery
from app.cqrs.queries.batch_upload import GetBatchUploadQuery
from app.cqrs.queries.calendar import GetCalendarEventQuery, GetCalendarEventsQuery
from app.cqrs.queries.calendar_entry import GetCalendarEntriesQuery
from app.cqrs.queries.category import GetCategoriesQuery, GetCategoryQuery
from app.cqrs.queries.clothing import (
    GetClothingQuery,
    GetWardrobeQuery,
    SearchClothingQuery,
)
from app.cqrs.queries.conversation import GetConversationQuery, ListConversationsQuery
from app.cqrs.queries.outfit import GetOutfitItemsQuery, GetOutfitQuery, GetOutfitsQuery
from app.services.auth_service import AuthService
from app.services.calendar_entry_service import CalendarEntryService
from app.services.calendar_event_service import CalendarEventService
from app.services.category_service import CategoryService
from app.services.clothing_item_service import ClothingItemService
from app.services.outfit_service import OutfitService


def build_command_dispatcher(
    *,
    auth_service: AuthService,
    category_service: CategoryService,
    clothing_item_service: ClothingItemService,
    outfit_service: OutfitService,
    calendar_event_service: CalendarEventService,
    calendar_entry_service: CalendarEntryService | None = None,
    conversation_service: ConversationService,
    adelle_service: AdelleService,
) -> CommandDispatcher:
    """Create a CommandDispatcher with every domain command registered."""
    dispatcher = CommandDispatcher()

    # Auth / profile
    dispatcher.register(RegisterUserCommand, RegisterUserCommandHandler(auth_service).handle)
    dispatcher.register(CreateInviteCommand, CreateInviteCommandHandler(auth_service).handle)
    dispatcher.register(
        RegisterWithInviteCommand,
        RegisterWithInviteCommandHandler(auth_service).handle,
    )
    dispatcher.register(AcceptTermsCommand, AcceptTermsCommandHandler(auth_service).handle)
    dispatcher.register(LoginUserCommand, LoginUserCommandHandler(auth_service).handle)
    dispatcher.register(
        ChangePasswordCommand,
        ChangePasswordCommandHandler(auth_service).handle,
    )
    dispatcher.register(
        UpdateProfileCommand,
        UpdateProfileCommandHandler(auth_service).handle,
    )
    dispatcher.register(
        UpdateStylePreferencesCommand,
        UpdateStylePreferencesCommandHandler(auth_service).handle,
    )
    dispatcher.register(UploadAvatarCommand, UploadAvatarCommandHandler(auth_service).handle)
    dispatcher.register(DeleteAvatarCommand, DeleteAvatarCommandHandler(auth_service).handle)
    dispatcher.register(DeleteAccountCommand, DeleteAccountCommandHandler(auth_service).handle)

    # Categories
    dispatcher.register(
        CreateCategoryCommand,
        CreateCategoryCommandHandler(category_service).handle,
    )
    dispatcher.register(
        UpdateCategoryCommand,
        UpdateCategoryCommandHandler(category_service).handle,
    )
    dispatcher.register(
        DeleteCategoryCommand,
        DeleteCategoryCommandHandler(category_service).handle,
    )

    # Clothing
    dispatcher.register(
        CreateClothingCommand,
        CreateClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        UpdateClothingCommand,
        UpdateClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        DeleteClothingCommand,
        DeleteClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        ToggleFavoriteCommand,
        ToggleFavoriteCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        UploadClothingImageCommand,
        UploadClothingImageCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        RemoveClothingImageCommand,
        RemoveClothingImageCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        UpdateClothingImageCropCommand,
        UpdateClothingImageCropCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        UpdateClothingFashionMetadataCommand,
        UpdateClothingFashionMetadataCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        ReanalyzeClothingCommand,
        ReanalyzeClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        StartBatchUploadCommand,
        StartBatchUploadCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        SaveBatchUploadCommand,
        SaveBatchUploadCommandHandler(clothing_item_service).handle,
    )

    # Outfits
    dispatcher.register(
        CreateOutfitCommand,
        CreateOutfitCommandHandler(outfit_service).handle,
    )
    dispatcher.register(
        UpdateOutfitCommand,
        UpdateOutfitCommandHandler(outfit_service).handle,
    )
    dispatcher.register(
        DeleteOutfitCommand,
        DeleteOutfitCommandHandler(outfit_service).handle,
    )
    dispatcher.register(
        ToggleFavoriteOutfitCommand,
        ToggleFavoriteOutfitCommandHandler(outfit_service).handle,
    )
    dispatcher.register(
        AddOutfitItemCommand,
        AddOutfitItemCommandHandler(outfit_service).handle,
    )
    dispatcher.register(
        RemoveOutfitItemCommand,
        RemoveOutfitItemCommandHandler(outfit_service).handle,
    )

    # Calendar
    dispatcher.register(
        CreateCalendarEventCommand,
        CreateCalendarEventCommandHandler(calendar_event_service).handle,
    )
    dispatcher.register(
        UpdateCalendarEventCommand,
        UpdateCalendarEventCommandHandler(calendar_event_service).handle,
    )
    dispatcher.register(
        DeleteCalendarEventCommand,
        DeleteCalendarEventCommandHandler(calendar_event_service).handle,
    )
    dispatcher.register(
        AssignCalendarEntryCommand,
        AssignCalendarEntryCommandHandler(calendar_entry_service).handle,
    )
    dispatcher.register(
        ClearCalendarEntryCommand,
        ClearCalendarEntryCommandHandler(calendar_entry_service).handle,
    )

    # Conversations / AI
    dispatcher.register(
        CreateConversationCommand,
        CreateConversationCommandHandler(conversation_service).handle,
    )
    dispatcher.register(
        RenameConversationCommand,
        RenameConversationCommandHandler(conversation_service).handle,
    )
    dispatcher.register(
        DeleteConversationCommand,
        DeleteConversationCommandHandler(conversation_service).handle,
    )
    dispatcher.register(
        SendMessageCommand,
        SendMessageCommandHandler(adelle_service).handle,
    )
    dispatcher.register(
        StreamMessageCommand,
        StreamMessageCommandHandler(adelle_service).handle,
    )

    return dispatcher


def build_query_dispatcher(
    *,
    auth_service: AuthService,
    category_service: CategoryService,
    clothing_item_service: ClothingItemService,
    outfit_service: OutfitService,
    calendar_event_service: CalendarEventService,
    calendar_entry_service: CalendarEntryService | None = None,
    conversation_service: ConversationService,
    get_dashboard_analytics_handler: GetDashboardAnalyticsQueryHandler,
) -> QueryDispatcher:
    """Create a QueryDispatcher with every domain query registered."""
    dispatcher = QueryDispatcher()

    dispatcher.register(
        GetCurrentUserQuery,
        GetCurrentUserQueryHandler(auth_service).handle,
    )
    dispatcher.register(
        GetCategoriesQuery,
        GetCategoriesQueryHandler(category_service).handle,
    )
    dispatcher.register(
        GetCategoryQuery,
        GetCategoryQueryHandler(category_service).handle,
    )
    dispatcher.register(
        GetWardrobeQuery,
        GetWardrobeQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        GetClothingQuery,
        GetClothingQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        SearchClothingQuery,
        SearchClothingQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        GetBatchUploadQuery,
        GetBatchUploadQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        GetOutfitsQuery,
        GetOutfitsQueryHandler(outfit_service).handle,
    )
    dispatcher.register(
        GetOutfitQuery,
        GetOutfitQueryHandler(outfit_service).handle,
    )
    dispatcher.register(
        GetOutfitItemsQuery,
        GetOutfitItemsQueryHandler(outfit_service).handle,
    )
    dispatcher.register(
        GetDashboardAnalyticsQuery,
        get_dashboard_analytics_handler.handle,
    )
    dispatcher.register(
        GetCalendarEventsQuery,
        GetCalendarEventsQueryHandler(calendar_event_service).handle,
    )
    dispatcher.register(
        GetCalendarEventQuery,
        GetCalendarEventQueryHandler(calendar_event_service).handle,
    )
    dispatcher.register(
        GetCalendarEntriesQuery,
        GetCalendarEntriesQueryHandler(calendar_entry_service).handle,
    )
    dispatcher.register(
        ListConversationsQuery,
        ListConversationsQueryHandler(conversation_service).handle,
    )
    dispatcher.register(
        GetConversationQuery,
        GetConversationQueryHandler(conversation_service).handle,
    )

    return dispatcher
