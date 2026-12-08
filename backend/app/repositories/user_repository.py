"""User data access layer."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Repository for user persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def exists_by_id(self, user_id: UUID) -> bool:
        """Query scalar ownership rather than accepting an ORM identity-map hit."""
        return self._session.scalar(
            select(User.id).where(User.id == user_id)
        ) is not None

    def get_by_id(self, user_id: UUID) -> User | None:
        """Return a user by primary key."""
        return self._session.get(User, user_id)

    def earliest_user(self) -> User | None:
        """Return the account created first. That account is the owner when no email is configured."""
        statement = select(User).order_by(User.created_at.asc(), User.id.asc()).limit(1)
        return self._session.scalar(statement)

    def get_by_email(self, email: str) -> User | None:
        """Return a user by email address."""
        statement = select(User).where(User.email == email)
        return self._session.scalar(statement)

    def create(self, email: str, password_hash: str, display_name: str) -> User:
        """Persist a new user account."""
        user = User(
            email=email,
            password_hash=password_hash,
            display_name=display_name,
        )
        self._session.add(user)
        self._session.flush()
        from app.models.account_lifecycle import AccountLifecycle
        self._session.add(AccountLifecycle(user_id=user.id, state="active", generation=0))
        self._session.commit()
        self._session.refresh(user)
        return user

    def update_avatar_url(self, user: User, avatar_url: str | None) -> User:
        """Persist the user's profile image path."""
        user.avatar_url = avatar_url
        self._session.add(user)
        self._session.commit()
        self._session.refresh(user)
        return user

    def update_profile(
        self,
        user: User,
        *,
        email: str,
        display_name: str,
        style_preferences: dict | None,
    ) -> User:
        """Persist profile fields for the authenticated user."""
        user.email = email
        user.display_name = display_name
        user.style_preferences = style_preferences
        self._session.add(user)
        self._session.commit()
        self._session.refresh(user)
        return user

    def mark_terms_accepted(self, user: User, accepted_at: datetime) -> User:
        """Record the first time the user accepts the terms. Later calls keep it."""
        if user.terms_accepted_at is not None:
            return user
        user.terms_accepted_at = accepted_at
        self._session.add(user)
        self._session.commit()
        self._session.refresh(user)
        return user

    def update_password_hash(self, user: User, password_hash: str) -> User:
        """Persist a new password hash for the user."""
        user.password_hash = password_hash
        self._session.add(user)
        self._session.commit()
        self._session.refresh(user)
        return user
