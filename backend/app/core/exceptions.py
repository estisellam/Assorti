"""Application-specific exceptions."""

from typing import Any


class AppError(Exception):
    """Base exception for domain and application errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class DatabaseUnavailableError(AppError):
    """Raised when the database cannot be reached (paused Azure SQL, network)."""

    def __init__(self) -> None:
        super().__init__(
            code="DATABASE_UNAVAILABLE",
            message=(
                "The database is not available right now. "
                "Azure SQL often pauses on the free tier — wait about a minute "
                "and try again."
            ),
            status_code=503,
        )


class TermsNotAcceptedError(AppError):
    """Raised when an account uses the product before accepting the terms."""

    def __init__(self) -> None:
        super().__init__(
            code="TERMS_NOT_ACCEPTED",
            message="Accept the terms of use before continuing.",
            status_code=403,
        )


class NotOwnerError(AppError):
    """Raised when a non-owner tries to mint an invite."""

    def __init__(self) -> None:
        super().__init__(
            code="NOT_OWNER",
            message="Only the owner account can create invite links.",
            status_code=403,
        )


class InvalidInviteError(AppError):
    """Raised when an invite link is missing, expired, or already used."""

    def __init__(self) -> None:
        super().__init__(
            code="INVALID_INVITE",
            message="This invite link is not valid. Ask the owner for a new one.",
            status_code=400,
        )


class EmailAlreadyRegisteredError(AppError):
    """Raised when registering with an email that already exists."""

    def __init__(self) -> None:
        super().__init__(
            code="EMAIL_ALREADY_REGISTERED",
            message="A user with this email is already registered.",
            status_code=409,
        )


class InvalidCredentialsError(AppError):
    """Raised when login credentials are invalid."""

    def __init__(self) -> None:
        super().__init__(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=401,
        )


class InvalidTokenError(AppError):
    """Raised when a JWT is missing, expired, or malformed."""

    def __init__(self) -> None:
        super().__init__(
            code="INVALID_TOKEN",
            message="Could not validate credentials.",
            status_code=401,
        )


class InactiveUserError(AppError):
    """Raised when an inactive user attempts to authenticate."""

    def __init__(self) -> None:
        super().__init__(
            code="INACTIVE_USER",
            message="This account is inactive.",
            status_code=403,
        )


class ClothingItemNotFoundError(AppError):
    """Raised when a clothing item cannot be found for the current user."""

    def __init__(self) -> None:
        super().__init__(
            code="CLOTHING_ITEM_NOT_FOUND",
            message="The requested clothing item was not found.",
            status_code=404,
        )


class CategoryNotFoundError(AppError):
    """Raised when a category cannot be found."""

    def __init__(self) -> None:
        super().__init__(
            code="CATEGORY_NOT_FOUND",
            message="The requested category was not found.",
            status_code=404,
        )


class CategoryReadOnlyError(AppError):
    """Raised when attempting to modify a system category."""

    def __init__(self) -> None:
        super().__init__(
            code="CATEGORY_READ_ONLY",
            message="System categories cannot be modified.",
            status_code=403,
        )


class CategoryInUseError(AppError):
    """Raised when attempting to delete a category assigned to clothing items."""

    def __init__(self) -> None:
        super().__init__(
            code="CATEGORY_IN_USE",
            message="Cannot delete a category that is used by clothing items.",
            status_code=409,
        )


class InvalidGarmentMetadataError(AppError):
    """Raised when confirmed fashion metadata violates the taxonomy."""

    def __init__(self, message: str = "Invalid garment metadata.") -> None:
        super().__init__(
            code="INVALID_GARMENT_METADATA",
            message=message,
            status_code=422,
        )


class CategoryAlreadyExistsError(AppError):
    """Raised when creating or renaming a category to an existing name."""

    def __init__(self) -> None:
        super().__init__(
            code="CATEGORY_ALREADY_EXISTS",
            message="A category with this name already exists.",
            status_code=409,
        )


class OutfitNotFoundError(AppError):
    """Raised when an outfit cannot be found for the current user."""

    def __init__(self) -> None:
        super().__init__(
            code="OUTFIT_NOT_FOUND",
            message="The requested outfit was not found.",
            status_code=404,
        )


class CalendarEventNotFoundError(AppError):
    """Raised when a calendar event cannot be found for the current user."""

    def __init__(self) -> None:
        super().__init__(
            code="CALENDAR_EVENT_NOT_FOUND",
            message="The requested calendar event was not found.",
            status_code=404,
        )


class CalendarEntryNotFoundError(AppError):
    """Raised when a day has no outfit assignment for the current user."""

    def __init__(self) -> None:
        super().__init__(
            code="CALENDAR_ENTRY_NOT_FOUND",
            message="No outfit is assigned to that day.",
            status_code=404,
        )


class OutfitItemAlreadyExistsError(AppError):
    """Raised when an outfit already contains a clothing item."""

    def __init__(self) -> None:
        super().__init__(
            code="OUTFIT_ITEM_ALREADY_EXISTS",
            message="This clothing item is already in the outfit.",
            status_code=409,
        )


class OutfitItemNotFoundError(AppError):
    """Raised when an outfit item association cannot be found."""

    def __init__(self) -> None:
        super().__init__(
            code="OUTFIT_ITEM_NOT_FOUND",
            message="This clothing item is not in the outfit.",
            status_code=404,
        )


class IncorrectPasswordError(AppError):
    """Raised when the current password is incorrect."""

    def __init__(self) -> None:
        super().__init__(
            code="INCORRECT_PASSWORD",
            message="Current password is incorrect.",
            status_code=401,
        )


class InvalidImageTypeError(AppError):
    """Raised when an uploaded image has an unsupported type."""

    def __init__(self) -> None:
        super().__init__(
            code="INVALID_IMAGE_TYPE",
            message="Unsupported image type. Allowed types: jpg, jpeg, png, webp.",
            status_code=422,
        )


class ImageTooLargeError(AppError):
    """Raised when an uploaded image exceeds the size limit."""

    def __init__(self) -> None:
        super().__init__(
            code="IMAGE_TOO_LARGE",
            message="Image file exceeds the maximum size of 5 MB.",
            status_code=422,
        )


class ConversationNotFoundError(AppError):
    """Raised when a conversation cannot be found for the current user."""

    def __init__(self) -> None:
        super().__init__(
            code="CONVERSATION_NOT_FOUND",
            message="The requested conversation was not found.",
            status_code=404,
        )


class PromptInjectionError(AppError):
    """Raised when a user message appears to be a prompt injection attempt."""

    def __init__(self) -> None:
        super().__init__(
            code="PROMPT_INJECTION_DETECTED",
            message="Your message could not be processed because it violates safety rules.",
            status_code=400,
        )


class InvalidAIResponseError(AppError):
    """Raised when the LLM returns content that cannot be parsed as valid JSON."""

    def __init__(self, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            code="INVALID_AI_RESPONSE",
            message="The stylist returned an invalid response.",
            status_code=502,
            details=details or {},
        )


class AIResponseValidationError(AppError):
    """Raised when a parsed AI response fails validation and cannot be repaired."""

    def __init__(self, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            code="AI_RESPONSE_VALIDATION_ERROR",
            message="The stylist response could not be validated.",
            status_code=502,
            details=details or {},
        )


class InsufficientWardrobeDataError(AppError):
    """Raised when Adèle lacks enough wardrobe data to respond confidently."""

    def __init__(self, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            code="INSUFFICIENT_WARDROBE_DATA",
            message="There is not enough wardrobe data to provide a confident stylist recommendation.",
            status_code=422,
            details=details or {},
        )


class InvalidImageReferenceError(AppError):
    """A client-supplied file reference is outside its owner's image scope."""

    def __init__(self) -> None:
        super().__init__(code="INVALID_IMAGE_REFERENCE", message="Invalid image reference.", status_code=422)
