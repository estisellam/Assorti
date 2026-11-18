"""Tests for dashboard wardrobe category strip."""

from __future__ import annotations

from modules.dashboard.model import DashboardModel
from modules.dashboard.presenter import DashboardPresenter


class _FakeView:
    def __init__(self) -> None:
        self.categories_payload: list[dict] = []

    def set_categories(self, categories: list[dict]) -> None:
        self.categories_payload = categories

    def search_text(self) -> str:
        return ""

    def current_filters(self) -> dict:
        return {"season": "", "occasion": "", "favorites_only": False}

    def set_hero_content(self, **kwargs) -> None:
        _ = kwargs

    def set_compact_stats(self, **kwargs) -> None:
        _ = kwargs

    def set_recent_items(self, *args, **kwargs) -> None:
        _ = (args, kwargs)

    def set_filter_state_active(self, _is_active: bool) -> None:
        return None

    def set_empty_filter_message_visible(self, _is_visible: bool) -> None:
        return None

    def set_inspiration_outfit(self, *args, **kwargs) -> None:
        _ = (args, kwargs)


class _FakeModel(DashboardModel):
    def __init__(self) -> None:
        pass


def test_category_cards_include_zero_item_categories() -> None:
    presenter = DashboardPresenter.__new__(DashboardPresenter)
    presenter._category_summaries = [
        {
            "category": {"id": "1", "name": "Tops", "sort_order": 1, "icon": "shirt"},
            "item_count": 0,
        },
        {
            "category": {"id": "2", "name": "Shoes", "sort_order": 5, "icon": "shoe"},
            "item_count": 3,
        },
    ]

    cards = DashboardPresenter._category_cards(presenter, [], "", {})

    assert [card["name"] for card in cards] == ["Tops", "Shoes"]
    assert cards[0]["count"] == 0
    assert cards[1]["count"] == 3


def test_update_category_cards_forwards_all_categories() -> None:
    view = _FakeView()
    presenter = DashboardPresenter.__new__(DashboardPresenter)
    presenter.view = view
    presenter._clothing_items = []
    presenter._category_summaries = [
        {
            "category": {"id": "1", "name": "Dresses", "sort_order": 2},
            "item_count": 0,
        }
    ]

    DashboardPresenter._update_category_cards(presenter)

    assert view.categories_payload[0]["name"] == "Dresses"
    assert view.categories_payload[0]["count"] == 0
