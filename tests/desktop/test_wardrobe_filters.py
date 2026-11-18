"""Interaction regressions for Wardrobe filter controls."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy, QTest

from modules.wardrobe.presenter import WardrobePresenter
from modules.wardrobe.view import WardrobeView


def _show_filters(view: WardrobeView, qapp) -> None:
    view.resize(1200, 800)
    view.show()
    qapp.processEvents()
    QTest.mouseClick(view._filter_button, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert view._filters_panel.isVisible()


def test_all_wardrobe_dropdowns_receive_clicks_and_open(qapp) -> None:
    """No unmanaged responsive field may cover the dropdown controls."""
    view = WardrobeView()
    view.set_categories([{"id": "tops", "name": "Tops"}])
    _show_filters(view, qapp)

    combos = (
        view._sort_combo,
        view._category_filter,
        view._season_filter,
        view._occasion_filter,
        view._color_filter,
    )
    for combo in combos:
        click_position = combo.mapTo(view, combo.rect().center())
        assert view.childAt(click_position) is combo
        QTest.mouseClick(combo, Qt.MouseButton.LeftButton)
        qapp.processEvents()
        assert combo.view().isVisible()
        combo.hidePopup()

    view.close()
    view.deleteLater()


def test_filter_selection_updates_state_and_emits_refresh(qapp) -> None:
    """Selecting each filter updates current_filters and requests new results."""
    view = WardrobeView()
    view.set_categories([{"id": "tops", "name": "Tops"}])
    spy = QSignalSpy(view.filters_changed)

    view._category_filter.setCurrentIndex(1)
    view._season_filter.setCurrentIndex(1)
    view._occasion_filter.setCurrentIndex(1)
    view._color_filter.setCurrentIndex(1)
    qapp.processEvents()

    filters = view.current_filters()
    assert filters["category_id"] == "tops"
    assert filters["season"]
    assert filters["occasion"]
    assert filters["color"]
    assert spy.count() == 4


class _RecordingWardrobeModel:
    """Minimal model double recording filters passed by the presenter."""

    def __init__(self) -> None:
        self.filter_calls: list[dict[str, Any]] = []

    def list_categories(self) -> list[dict[str, Any]]:
        return [{"id": "tops", "name": "Tops"}]

    def list_items(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        self.filter_calls.append(dict(filters))
        return []

    def count_outfits(self) -> int:
        return 0

    def resolve_media_url(self, _path: str) -> None:
        return None

    def load_media(self, _url: str) -> bytes:
        return b""


def test_presenter_refreshes_results_and_preserves_category_selection(qapp) -> None:
    """A category change reloads through the presenter without resetting itself."""
    view = WardrobeView()
    model = _RecordingWardrobeModel()
    presenter = WardrobePresenter(view, model)

    view._category_filter.setCurrentIndex(1)
    qapp.processEvents()

    assert presenter.view is view
    assert len(model.filter_calls) == 2
    assert model.filter_calls[-1]["category_id"] == "tops"
    assert view.current_filters()["category_id"] == "tops"
