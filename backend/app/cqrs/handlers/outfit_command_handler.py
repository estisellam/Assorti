"""Outfit command handlers delegating to OutfitService."""

from app.cqrs.commands.outfit import (
    AddOutfitItemCommand,
    CreateOutfitCommand,
    DeleteOutfitCommand,
    RemoveOutfitItemCommand,
    ToggleFavoriteOutfitCommand,
    UpdateOutfitCommand,
)
from app.schemas.outfit import OutfitResponse, OutfitUpdate
from app.services.outfit_service import OutfitService


class CreateOutfitCommandHandler:
    """Handle CreateOutfitCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: CreateOutfitCommand) -> OutfitResponse:
        """Persist a new outfit."""
        return self._outfit_service.create_outfit(command.user, command.payload)


# Backward-compatible alias.
SaveOutfitCommandHandler = CreateOutfitCommandHandler


class UpdateOutfitCommandHandler:
    """Handle UpdateOutfitCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: UpdateOutfitCommand) -> OutfitResponse:
        """Update an outfit."""
        return self._outfit_service.update_outfit(
            command.user,
            command.outfit_id,
            command.payload,
        )


class DeleteOutfitCommandHandler:
    """Handle DeleteOutfitCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: DeleteOutfitCommand) -> None:
        """Delete an outfit."""
        self._outfit_service.delete_outfit(command.user, command.outfit_id)


class ToggleFavoriteOutfitCommandHandler:
    """Handle ToggleFavoriteOutfitCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: ToggleFavoriteOutfitCommand) -> OutfitResponse:
        """Set the outfit favorite flag."""
        return self._outfit_service.update_outfit(
            command.user,
            command.outfit_id,
            OutfitUpdate(is_favorite=command.is_favorite),
        )


class AddOutfitItemCommandHandler:
    """Handle AddOutfitItemCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: AddOutfitItemCommand) -> OutfitResponse:
        """Add a clothing item to an outfit."""
        return self._outfit_service.add_outfit_item(
            command.user,
            command.outfit_id,
            command.clothing_item_id,
        )


class RemoveOutfitItemCommandHandler:
    """Handle RemoveOutfitItemCommand via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, command: RemoveOutfitItemCommand) -> OutfitResponse:
        """Remove a clothing item from an outfit."""
        return self._outfit_service.remove_outfit_item(
            command.user,
            command.outfit_id,
            command.clothing_item_id,
        )
