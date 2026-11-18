"""CQRS command objects."""

from app.cqrs.commands.auth import (
    ChangePasswordCommand,
    DeleteAvatarCommand,
    LoginUserCommand,
    RegisterUserCommand,
    UpdateProfileCommand,
    UploadAvatarCommand,
)
from app.cqrs.commands.calendar import (
    CreateCalendarEventCommand,
    DeleteCalendarEventCommand,
    UpdateCalendarEventCommand,
)
from app.cqrs.commands.category import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from app.cqrs.commands.clothing import (
    CreateClothingCommand,
    DeleteClothingCommand,
    FavoriteClothingCommand,
    ReanalyzeClothingCommand,
    ToggleFavoriteCommand,
    UpdateClothingCommand,
    UpdateClothingFashionMetadataCommand,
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
    SaveOutfitCommand,
    ToggleFavoriteOutfitCommand,
    UpdateOutfitCommand,
)

__all__ = [
    "RegisterUserCommand",
    "LoginUserCommand",
    "ChangePasswordCommand",
    "UpdateProfileCommand",
    "UploadAvatarCommand",
    "DeleteAvatarCommand",
    "CreateCategoryCommand",
    "UpdateCategoryCommand",
    "DeleteCategoryCommand",
    "CreateClothingCommand",
    "UpdateClothingCommand",
    "DeleteClothingCommand",
    "ToggleFavoriteCommand",
    "FavoriteClothingCommand",
    "UploadClothingImageCommand",
    "UpdateClothingFashionMetadataCommand",
    "ReanalyzeClothingCommand",
    "CreateOutfitCommand",
    "SaveOutfitCommand",
    "UpdateOutfitCommand",
    "DeleteOutfitCommand",
    "ToggleFavoriteOutfitCommand",
    "AddOutfitItemCommand",
    "RemoveOutfitItemCommand",
    "CreateCalendarEventCommand",
    "UpdateCalendarEventCommand",
    "DeleteCalendarEventCommand",
    "CreateConversationCommand",
    "RenameConversationCommand",
    "DeleteConversationCommand",
    "SendMessageCommand",
    "StreamMessageCommand",
]
