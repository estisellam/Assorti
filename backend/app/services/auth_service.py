"""Authentication business logic."""

import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from uuid import UUID, uuid4

from app.config.settings import settings
from app.core.exceptions import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    IncorrectPasswordError,
    InvalidCredentialsError,
    InvalidInviteError,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models.invite import Invite
from app.models.user import User
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.events.types import EventType
from app.services.event_store_service import EventStoreService
from app.schemas.auth import (
    ChangePasswordRequest,
    InviteCreatedResponse,
    LoginRequest,
    RegisterRequest,
    StylePreferencesRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)
from app.utils.clothing_item_image_storage import (
    delete_user_avatar,
    save_user_avatar,
    validate_image_upload,
)


class AuthService:
    """Service for user registration and authentication."""

    def __init__(
        self,
        user_repository: UserRepository,
        event_store: EventStoreService | None = None,
        invite_repository: InviteRepository | None = None,
    ) -> None:
        self._user_repository = user_repository
        self._event_store = event_store
        self._invite_repository = invite_repository

    def register(self, payload: RegisterRequest) -> User:
        """Register a new user account."""
        normalized_email = self._normalize_email(payload.email)

        if self._user_repository.get_by_email(normalized_email) is not None:
            raise EmailAlreadyRegisteredError()

        password_hash = hash_password(payload.password)
        user = self._user_repository.create(
            email=normalized_email,
            password_hash=password_hash,
            display_name=payload.display_name.strip(),
        )
        self._append_event(
            event_type=EventType.USER_REGISTERED,
            aggregate_type="User",
            aggregate_id=user.id,
            user_id=user.id,
            payload={"email": user.email, "display_name": user.display_name},
        )
        return user

    def create_invite(self, created_by_user_id: UUID | None) -> InviteCreatedResponse:
        """Create a single-use signup link. The CLI passes no creator."""
        if created_by_user_id is not None:
            self._require_owner(created_by_user_id)
        repository = self._require_invite_repository()
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.invite_ttl_days)
        repository.create(
            token=token,
            created_by_user_id=created_by_user_id,
            expires_at=expires_at,
        )
        return InviteCreatedResponse(
            invite_url=self.invite_url(token),
            expires_at=expires_at,
        )

    def register_with_invite(self, token: str, payload: RegisterRequest) -> User:
        """Create an account from a single-use invite link."""
        repository = self._require_invite_repository()
        normalized_email = self._normalize_email(payload.email)
        if self._user_repository.get_by_email(normalized_email) is not None:
            raise EmailAlreadyRegisteredError()

        used_at = datetime.now(timezone.utc)
        invite = repository.mark_used_if_open(token.strip(), used_at)
        if invite is None:
            raise InvalidInviteError()
        try:
            user = self.register(payload)
        except Exception:
            repository.rollback()
            raise
        invite.used_by_user_id = user.id
        repository.commit()
        return user

    def accept_terms(self, user: User) -> UserResponse:
        """Record terms acceptance. The first timestamp is kept."""
        if user.terms_accepted_at is None:
            user = self._user_repository.mark_terms_accepted(
                user,
                datetime.now(timezone.utc),
            )
        return UserResponse.model_validate(user)

    @staticmethod
    def invite_url(token: str) -> str:
        """Build the web signup URL for an invite token."""
        base = settings.public_web_url.rstrip("/")
        return f"{base}/register?invite={quote(token, safe='')}"

    def _require_owner(self, user_id: UUID) -> None:
        """Allow invite creation only for the configured owner, or the earliest account."""
        from app.core.exceptions import NotOwnerError

        user = self._user_repository.get_by_id(user_id)
        if user is None:
            raise NotOwnerError()
        configured = settings.owner_email.strip().lower()
        if configured:
            if user.email.lower() != configured:
                raise NotOwnerError()
            return
        earliest = self._user_repository.earliest_user()
        if earliest is None or earliest.id != user.id:
            raise NotOwnerError()

    def _require_invite_repository(self) -> InviteRepository:
        if self._invite_repository is None:
            raise InvalidInviteError()
        return self._invite_repository

    @staticmethod
    def _require_open_invite(invite: Invite | None) -> None:
        if invite is None or invite.used_at is not None:
            raise InvalidInviteError()
        expires_at = invite.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise InvalidInviteError()

    def login(self, payload: LoginRequest) -> TokenResponse:
        """Authenticate a user and return a JWT access token."""
        user = self._authenticate(payload.email, payload.password)
        access_token = create_access_token(user.id)
        expires_in = settings.access_token_expire_minutes * 60
        self._append_event(
            event_type=EventType.USER_LOGGED_IN,
            aggregate_type="User",
            aggregate_id=user.id,
            user_id=user.id,
            payload={"email": user.email},
        )

        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
        )

    def get_current_user_profile(self, user: User) -> UserResponse:
        """Return the authenticated user's public profile."""
        return UserResponse.model_validate(user)

    def upload_avatar(
        self,
        user: User,
        filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> UserResponse:
        """Upload or replace the authenticated user's profile image."""
        validate_image_upload(filename, content_type, len(content))
        # Decode before saving and re-encode pixels only; reject malformed files
        # and strip embedded metadata rather than retaining arbitrary payloads.
        from io import BytesIO
        import warnings

        from PIL import Image, ImageOps, UnidentifiedImageError
        from app.core.exceptions import InvalidImageTypeError

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(content)) as image:
                    if image.width * image.height > 20_000_000:
                        raise InvalidImageTypeError()
                    image.load()
                    pixels = ImageOps.exif_transpose(image).convert("RGB")
                    pixels.thumbnail((1024, 1024))
                    output = BytesIO()
                    pixels.save(output, format="JPEG", quality=90)
                    content = output.getvalue()
        except (UnidentifiedImageError, OSError, ValueError,
                Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise InvalidImageTypeError() from exc
        extension = ".jpg"
        new_filename = f"{uuid4()}{extension}"
        new_avatar_url = save_user_avatar(user.id, new_filename, content)
        previous_avatar_url = user.avatar_url

        try:
            updated_user = self._user_repository.update_avatar_url(user, new_avatar_url)
        except Exception:
            delete_user_avatar(new_avatar_url, user_id=user.id)
            raise

        delete_user_avatar(previous_avatar_url, user_id=user.id)
        return UserResponse.model_validate(updated_user)

    def delete_avatar(self, user: User) -> UserResponse:
        """Remove the authenticated user's profile image."""
        previous_avatar_url = user.avatar_url
        updated_user = self._user_repository.update_avatar_url(user, None)
        delete_user_avatar(previous_avatar_url, user_id=user.id)
        return UserResponse.model_validate(updated_user)

    def update_profile(self, user: User, payload: UpdateProfileRequest) -> UserResponse:
        """Update the authenticated user's profile details."""
        normalized_email = self._normalize_email(str(payload.email))
        if normalized_email != user.email:
            existing_user = self._user_repository.get_by_email(normalized_email)
            if existing_user is not None and existing_user.id != user.id:
                raise EmailAlreadyRegisteredError()

        display_name = f"{payload.first_name.strip()} {payload.last_name.strip()}".strip()
        style_preferences = dict(user.style_preferences or {})
        style_preferences["profile"] = {
            "first_name": payload.first_name.strip(),
            "last_name": payload.last_name.strip(),
            "phone": payload.phone.strip(),
            "birth_date": payload.birth_date.strip(),
            "gender": payload.gender.strip(),
            "address": payload.address.strip(),
            "city": payload.city.strip(),
            "postal_code": payload.postal_code.strip(),
            "bio": payload.bio.strip(),
        }

        updated_user = self._user_repository.update_profile(
            user,
            email=normalized_email,
            display_name=display_name,
            style_preferences=style_preferences,
        )
        return UserResponse.model_validate(updated_user)

    def update_style_preferences(
        self, user: User, payload: StylePreferencesRequest
    ) -> UserResponse:
        """Persist the authenticated user's curated style taste.

        Stored under a dedicated "taste" key so it never collides with the
        "profile" key (update_profile) or the AI-learned keys written by
        app/api/recommendations.py on the same style_preferences JSON column.
        """
        style_preferences = dict(user.style_preferences or {})
        style_preferences["taste"] = {
            "brands": [value.strip() for value in payload.brands if value.strip()],
            "colors": [value.strip() for value in payload.colors if value.strip()],
            "occasions": [value.strip() for value in payload.occasions if value.strip()],
            "seasons": [value.strip() for value in payload.seasons if value.strip()],
            "styles": [value.strip() for value in payload.styles if value.strip()],
        }

        updated_user = self._user_repository.update_profile(
            user,
            email=user.email,
            display_name=user.display_name,
            style_preferences=style_preferences,
        )
        return UserResponse.model_validate(updated_user)

    def change_password(self, user: User, payload: ChangePasswordRequest) -> None:
        """Change the authenticated user's password."""
        if not verify_password(payload.current_password, user.password_hash):
            raise IncorrectPasswordError()

        password_hash = hash_password(payload.new_password)
        self._user_repository.update_password_hash(user, password_hash)

    def delete_account(self, user: User) -> None:
        """Erase owned personal rows and event streams (the privacy exception to append-only)."""

        from sqlalchemy import and_, delete, or_, select

        from app.models.ai_conversation import AIConversation
        from app.models.ai_message import AIMessage
        from app.models.calendar_entry import CalendarEntry
        from app.models.calendar_event import CalendarEvent
        from app.models.category import Category
        from app.models.clothing_item import ClothingItem
        from app.models.event import Event
        from app.models.outfit import Outfit
        from app.models.outfit_item import OutfitItem
        from app.models.recommendation_event import RecommendationEvent
        from app.utils.clothing_item_image_storage import delete_user_image_files
        from app.events.types import AggregateType

        session = self._user_repository._session
        user_id = user.id
        from app.ai.cache.account_erasure import erase_account_snapshots

        # Fence publication before any irreversible filesystem/DB work. A
        # failed deletion remains fenced locally and can be safely retried.
        from sqlalchemy.orm import sessionmaker
        erase_account_snapshots(user_id, factory=sessionmaker(bind=session.get_bind()))
        # Never trust avatar_url or image_variants for account-wide file cleanup.
        # Fail visibly on filesystem errors rather than claiming complete erasure.
        delete_user_image_files(user_id)
        from app.storage.file_inventory import recover_owner_files, FileReconciliationError
        cleanup_factory = sessionmaker(bind=session.get_bind())
        recover_owner_files(user_id, factory=cleanup_factory, limit=1000)
        from app.models.stored_file import StoredFile
        if session.scalar(select(StoredFile.id).where(
            StoredFile.owner_id == user_id, StoredFile.state != 'deleted',
        ).limit(1)) is not None:
            raise FileReconciliationError('file_cleanup_incomplete')
        owned_streams = {AggregateType.USER: {str(user_id)}}
        for kind, model in ((AggregateType.CLOTHING_ITEM, ClothingItem),
                            (AggregateType.OUTFIT, Outfit),
                            (AggregateType.CONVERSATION, AIConversation)):
            owned_streams[kind] = {str(value) for value in session.scalars(select(model.id).where(model.user_id == user_id))}
        # Purge whole owned streams, including historical events with null user_id.
        # The authoritative owner column and owned read models determine scope;
        # client-controlled payload references must never authorize erasing a stream.
        for kind, aggregate_id in session.execute(
            select(Event.aggregate_type, Event.aggregate_id).where(Event.user_id == user_id).distinct()
        ):
            owned_streams.setdefault(kind, set()).add(aggregate_id)
        from app.ai.generation_once import erase_conversation_generations
        from app.ai.cancellation import erase_conversation_request

        for conversation_id in owned_streams.get(AggregateType.CONVERSATION, set()):
            try:
                scoped_id = UUID(str(conversation_id))
            except ValueError:
                continue
            erase_conversation_request(scoped_id)
            erase_conversation_generations(scoped_id)
        event_scopes = [Event.user_id == user_id]
        for kind, ids in owned_streams.items():
            if ids:
                event_scopes.append(and_(Event.aggregate_type == kind,
                                         Event.aggregate_id.in_([str(value) for value in ids]),
                                         or_(Event.user_id == user_id, Event.user_id.is_(None))))
        session.execute(delete(Event).where(or_(*event_scopes)))
        session.execute(delete(RecommendationEvent).where(RecommendationEvent.user_id == user_id))
        session.execute(delete(CalendarEntry).where(CalendarEntry.user_id == user_id))
        session.execute(delete(CalendarEvent).where(CalendarEvent.user_id == user_id))
        outfit_ids = list(session.scalars(select(Outfit.id).where(Outfit.user_id == user_id)))
        if outfit_ids:
            session.execute(delete(OutfitItem).where(OutfitItem.outfit_id.in_(outfit_ids)))
        session.execute(delete(Outfit).where(Outfit.user_id == user_id))
        session.execute(delete(ClothingItem).where(ClothingItem.user_id == user_id))
        conversation_ids = list(
            session.scalars(select(AIConversation.id).where(AIConversation.user_id == user_id))
        )
        if conversation_ids:
            session.execute(delete(AIMessage).where(AIMessage.conversation_id.in_(conversation_ids)))
        session.execute(delete(AIConversation).where(AIConversation.user_id == user_id))
        session.execute(
            delete(Category).where(Category.user_id == user_id, Category.is_system.is_(False))
        )
        from sqlalchemy import update
        from app.models.invite import Invite
        session.execute(
            update(Invite)
            .where(Invite.created_by_user_id == user_id)
            .values(created_by_user_id=None)
        )
        session.execute(
            update(Invite)
            .where(Invite.used_by_user_id == user_id)
            .values(used_by_user_id=None)
        )
        session.delete(user)
        from app.models.account_lifecycle import AccountLifecycle
        session.execute(update(AccountLifecycle).where(
            AccountLifecycle.user_id == user_id,
        ).values(state="deleted"))
        session.commit()
        session.expire_all()

    def _authenticate(self, email: str, password: str) -> User:
        """Validate credentials and return the authenticated user."""
        normalized_email = self._normalize_email(email)
        user = self._user_repository.get_by_email(normalized_email)

        if user is None or not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()

        from sqlalchemy.orm import sessionmaker
        from app.ai.cache.durable_erasure import owner_allowed
        if not user.is_active or not owner_allowed(
            user.id, sessionmaker(bind=self._user_repository._session.get_bind()),
        ):
            raise InactiveUserError()

        return user

    @staticmethod
    def _normalize_email(email: str) -> str:
        """Normalize email addresses for consistent storage and lookup."""
        return email.strip().lower()

    def _append_event(
        self,
        *,
        event_type: str,
        aggregate_type: str,
        aggregate_id: UUID,
        user_id: UUID,
        payload: dict | None = None,
    ) -> None:
        if self._event_store is None:
            return
        self._event_store.append(
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            event_type=event_type,
            user_id=user_id,
            payload=payload,
        )
