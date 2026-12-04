"""Create one invite link for the owner to share.

The first account cannot create a link from the profile page, so the owner
runs this before anyone has signed up:

    PYTHONPATH=backend python -m app.cli.create_invite
"""

from app.database.database import SessionLocal
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService


def issue_owner_invite() -> str:
    """Insert an invite with no creator and return the signup URL."""
    session = SessionLocal()
    try:
        service = AuthService(
            UserRepository(session),
            invite_repository=InviteRepository(session),
        )
        created = service.create_invite(created_by_user_id=None)
        return created.invite_url
    finally:
        session.close()


def main() -> None:
    """Print a signup link. The database must already be migrated."""
    print(issue_owner_invite())


if __name__ == "__main__":
    main()
