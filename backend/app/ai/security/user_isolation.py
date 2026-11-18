"""User isolation guarantees for the Adèle AI module."""

from uuid import UUID

USER_ISOLATION_RULES: tuple[str, ...] = (
    "Every AI request must execute within the authenticated user's scope.",
    "Repositories must filter every query by authenticated user_id.",
    "Never load wardrobe, outfit, or conversation data without ownership validation.",
    "Never trust client-supplied resource IDs without verifying ownership.",
    "Never include another user's wardrobe, outfits, preferences, or history in prompts.",
    "Reject unauthorized access with domain-specific not-found or forbidden errors.",
)


def assert_matching_user_scope(
    *,
    authenticated_user_id: UUID,
    resource_user_id: UUID,
) -> None:
    """Raise ValueError when a resource does not belong to the authenticated user."""
    if authenticated_user_id != resource_user_id:
        raise ValueError("Resource does not belong to the authenticated user.")


def normalize_user_scope(user_id: UUID) -> UUID:
    """Return the user scope identifier used for repository filtering."""
    return user_id
