"""Authentication command handlers delegating to AuthService."""

from app.cqrs.commands.auth import (
    ChangePasswordCommand,
    DeleteAccountCommand,
    DeleteAvatarCommand,
    LoginUserCommand,
    RegisterUserCommand,
    UpdateProfileCommand,
    UpdateStylePreferencesCommand,
    UploadAvatarCommand,
)
from app.models.user import User
from app.schemas.auth import TokenResponse, UserResponse
from app.services.auth_service import AuthService


class RegisterUserCommandHandler:
    """Handle RegisterUserCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: RegisterUserCommand) -> User:
        """Register a new user."""
        return self._auth_service.register(command.payload)


class LoginUserCommandHandler:
    """Handle LoginUserCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: LoginUserCommand) -> TokenResponse:
        """Authenticate and return a token."""
        return self._auth_service.login(command.payload)


class ChangePasswordCommandHandler:
    """Handle ChangePasswordCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: ChangePasswordCommand) -> None:
        """Change the authenticated user's password."""
        self._auth_service.change_password(command.user, command.payload)


class UpdateProfileCommandHandler:
    """Handle UpdateProfileCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: UpdateProfileCommand) -> UserResponse:
        """Update the authenticated user's profile."""
        return self._auth_service.update_profile(command.user, command.payload)


class UpdateStylePreferencesCommandHandler:
    """Handle UpdateStylePreferencesCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: UpdateStylePreferencesCommand) -> UserResponse:
        """Update the authenticated user's curated style taste."""
        return self._auth_service.update_style_preferences(command.user, command.payload)


class UploadAvatarCommandHandler:
    """Handle UploadAvatarCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: UploadAvatarCommand) -> UserResponse:
        """Upload or replace the user's avatar."""
        return self._auth_service.upload_avatar(
            user=command.user,
            filename=command.filename,
            content_type=command.content_type,
            content=command.content,
        )


class DeleteAvatarCommandHandler:
    """Handle DeleteAvatarCommand via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: DeleteAvatarCommand) -> UserResponse:
        """Remove the user's avatar."""
        return self._auth_service.delete_avatar(command.user)


class DeleteAccountCommandHandler:
    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, command: DeleteAccountCommand) -> None:
        self._auth_service.delete_account(command.user)
