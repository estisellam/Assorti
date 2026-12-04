"""Authentication API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in the service layer.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.config.settings import settings
from app.core.dependencies import CurrentUser, get_command_dispatcher, get_query_dispatcher
from app.core.rate_limit import limit
from app.core.security import create_image_access_token
from app.cqrs.commands.auth import (
    AcceptTermsCommand,
    ChangePasswordCommand,
    CreateInviteCommand,
    DeleteAvatarCommand,
    LoginUserCommand,
    RegisterUserCommand,
    RegisterWithInviteCommand,
    UpdateProfileCommand,
    UpdateStylePreferencesCommand,
    UploadAvatarCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.auth import GetCurrentUserQuery
from app.schemas.auth import (
    ChangePasswordRequest,
    ImageTokenResponse,
    InviteCreatedResponse,
    LoginRequest,
    RegisterRequest,
    StylePreferencesRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register_user(
    payload: RegisterRequest,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Create a new user account."""
    if not settings.open_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sign-up is by invite only.",
        )
    user = command_dispatcher.execute(RegisterUserCommand(payload=payload))
    return UserResponse.model_validate(user)


@router.post(
    "/invites",
    response_model=InviteCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a single-use invite link",
)
def create_invite(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> InviteCreatedResponse:
    """The signed-in owner generates a link. The recipient signs up through it."""
    return command_dispatcher.execute(CreateInviteCommand(user=current_user))


@router.post(
    "/invites/{token}/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account from an invite link",
)
def register_with_invite(
    token: str,
    payload: RegisterRequest,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Consume a single-use invite and create the account."""
    user = command_dispatcher.execute(
        RegisterWithInviteCommand(token=token, payload=payload)
    )
    return UserResponse.model_validate(user)


@router.post(
    "/me/consent",
    response_model=UserResponse,
    summary="Accept the terms of use",
)
def accept_terms(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Record first-login terms acceptance. Repeating the call keeps the original time."""
    return command_dispatcher.execute(AcceptTermsCommand(user=current_user))


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(limit("login", 10, 300))],
    summary="Authenticate user and receive JWT access token",
)
def login_user(
    payload: LoginRequest,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> TokenResponse:
    """Authenticate with email and password."""
    return command_dispatcher.execute(LoginUserCommand(payload=payload))


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the current authenticated user",
)
def get_current_user_profile(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> UserResponse:
    """Return the profile of the authenticated user."""
    return query_dispatcher.execute(GetCurrentUserQuery(user=current_user))


@router.get(
    "/image-token",
    response_model=ImageTokenResponse,
    summary="Mint a short-lived token for authenticating <img> requests",
)
def issue_image_access_token(current_user: CurrentUser) -> ImageTokenResponse:
    """Browsers cannot attach the bearer token to <img src>; hand out a scoped substitute."""
    token = create_image_access_token(current_user.id)
    return ImageTokenResponse(
        token=token, expires_in=settings.image_token_expire_minutes * 60
    )


@router.post(
    "/me/avatar",
    response_model=UserResponse,
    summary="Upload or replace the current user's profile image",
)
async def upload_current_user_avatar(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
    image: Annotated[UploadFile, File(...)],
) -> UserResponse:
    """Upload a profile image for the authenticated user."""
    content = await image.read()
    return command_dispatcher.execute(
        UploadAvatarCommand(
            user=current_user,
            filename=image.filename,
            content_type=image.content_type,
            content=content,
        )
    )


@router.delete(
    "/me/avatar",
    response_model=UserResponse,
    summary="Remove the current user's profile image",
)
def delete_current_user_avatar(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Remove the authenticated user's profile image."""
    return command_dispatcher.execute(DeleteAvatarCommand(user=current_user))


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update the current authenticated user's profile",
)
def update_current_user_profile(
    payload: UpdateProfileRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Update profile details for the authenticated user."""
    return command_dispatcher.execute(
        UpdateProfileCommand(user=current_user, payload=payload)
    )


@router.put(
    "/me/style-preferences",
    response_model=UserResponse,
    summary="Update the current authenticated user's curated style taste",
)
def update_current_user_style_preferences(
    payload: StylePreferencesRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> UserResponse:
    """Update style preference chips (brands, colors, occasions, seasons, styles)."""
    return command_dispatcher.execute(
        UpdateStylePreferencesCommand(user=current_user, payload=payload)
    )


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change the current authenticated user's password",
)
def change_current_user_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Change the password for the authenticated user."""
    command_dispatcher.execute(
        ChangePasswordCommand(user=current_user, payload=payload)
    )


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Permanently delete the current user account",
)
def delete_current_user_account(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete the account, wardrobe, images, conversations, and related personal data."""
    from app.cqrs.commands.auth import DeleteAccountCommand

    command_dispatcher.execute(DeleteAccountCommand(user=current_user))
