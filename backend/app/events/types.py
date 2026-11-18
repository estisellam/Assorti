"""Canonical event type names for the Assorté event store."""

from __future__ import annotations


class AggregateType:
    """Supported event-sourced aggregate types."""

    CLOTHING_ITEM = "ClothingItem"
    OUTFIT = "Outfit"
    USER = "User"
    CONVERSATION = "Conversation"


class EventType:
    """Immutable event identifiers appended by the event store."""

    USER_REGISTERED = "UserRegistered"
    USER_LOGGED_IN = "UserLoggedIn"
    USER_ACCOUNT_DELETED = "UserAccountDeleted"

    CLOTHING_CREATED = "ClothingCreated"
    CLOTHING_UPDATED = "ClothingUpdated"
    CLOTHING_DELETED = "ClothingDeleted"
    CLOTHING_FAVORITED = "ClothingFavorited"

    OUTFIT_CREATED = "OutfitCreated"
    OUTFIT_UPDATED = "OutfitUpdated"
    OUTFIT_DELETED = "OutfitDeleted"
    OUTFIT_ITEM_ADDED = "OutfitItemAdded"
    OUTFIT_ITEM_REMOVED = "OutfitItemRemoved"
    # Legacy aliases retained for replay of older streams.
    OUTFIT_SAVED = "OutfitSaved"
    OUTFIT_GENERATED = "OutfitGenerated"

    CONVERSATION_STARTED = "ConversationStarted"
    CONVERSATION_RENAMED = "ConversationRenamed"
