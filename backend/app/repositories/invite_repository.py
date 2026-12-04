"""Invite link persistence."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invite import Invite


class InviteRepository:
    """Repository for invite persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_token(self, token: str) -> Invite | None:
        """Return an invite by its secret token."""
        return self._session.scalar(select(Invite).where(Invite.token == token))

    def create(
        self,
        *,
        token: str,
        created_by_user_id: UUID | None,
        expires_at: datetime,
    ) -> Invite:
        """Persist a new unused invite."""
        invite = Invite(
            token=token,
            created_by_user_id=created_by_user_id,
            expires_at=expires_at,
        )
        self._session.add(invite)
        self._session.commit()
        self._session.refresh(invite)
        return invite

    def commit(self) -> None:
        """Commit pending invite changes on the shared session."""
        self._session.commit()

    def rollback(self) -> None:
        """Drop pending invite changes when signup does not finish."""
        self._session.rollback()
