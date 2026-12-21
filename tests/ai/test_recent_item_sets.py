"""OutfitRepository.list_recent_item_sets covers saved and planned looks."""

from datetime import date, datetime, timedelta, timezone

from app.models.calendar_entry import CalendarEntry
from app.models.category import Category
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem
from app.models.user import User
from app.repositories.outfit_repository import OutfitRepository


def _seed(db_session):
    user = User(email="a@example.test", password_hash="x", display_name="A")
    other = User(email="b@example.test", password_hash="x", display_name="B")
    category = Category(name="Tops", slug="tops")
    db_session.add_all([user, other, category])
    db_session.flush()
    item = ClothingItem(user_id=user.id, category_id=category.id, name="Shirt")
    db_session.add(item)
    db_session.flush()
    return user, other, item


def _outfit(db_session, user, item, created):
    outfit = Outfit(user_id=user.id, name="Look", created_at=created)
    db_session.add(outfit)
    db_session.flush()
    db_session.add(OutfitItem(outfit_id=outfit.id, clothing_item_id=item.id))
    db_session.flush()
    return outfit


def test_returns_recent_saved_and_planned_looks_for_the_user_only(db_session):
    user, other, item = _seed(db_session)
    now = datetime.now(timezone.utc)
    _outfit(db_session, user, item, now - timedelta(days=2))
    old = _outfit(db_session, user, item, now - timedelta(days=30))
    db_session.add(CalendarEntry(user_id=user.id, entry_date=date.today(), outfit_id=old.id))
    _outfit(db_session, other, item, now - timedelta(days=1))
    db_session.commit()

    rows = OutfitRepository(db_session).list_recent_item_sets(
        user.id, since=now - timedelta(days=7)
    )

    assert len(rows) == 2
    assert all(ids == [item.id] for _, ids in rows)
