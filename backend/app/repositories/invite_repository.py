"""Invite link persistence."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.invite import Invite


class InviteRepository:
    """Repository for invite persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_token(self, token: str) -> Invite | None:
        """Return an invite by its secret token."""
        return self._session.scalar(select(Invite).where(Invite.token == token))

    def mark_used_if_open(self, token: str, used_at: datetime) -> Invite | None:
        """Consume an unused, unexpired invite. A concurrent second call changes no row."""
        result = self._session.execute(
            update(Invite)
            .where(
                Invite.token == token,
                Invite.used_at.is_(None),
                Invite.expires_at > used_at,
            )
            .values(used_at=used_at)
        )
        if result.rowcount != 1:
            return None
        self._session.flush()
        return self.get_by_token(token)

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
