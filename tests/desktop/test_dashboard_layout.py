"""Presentation regressions for the compact Quiet Luxury Overview layout."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from modules.dashboard.view import DashboardView


def test_overview_keeps_primary_content_above_the_fold(qapp) -> None:
    """Hero copy, wardrobe content, and right rail share a compact top edge."""
    view = DashboardView("St.")
    view.resize(1200, 800)
    view.show()
    qapp.processEvents()

    hero_copy = view.findChild(QWidget, "editorialHeroCopy")
    wardrobe_heading = next(
        label
        for label in view.findChildren(QLabel)
        if label.text().lower() == "your wardrobe"
    )

    assert hero_copy is not None
    assert view._content.layout().contentsMargins().top() == 0
    assert hero_copy.layout().contentsMargins().top() == 30
    assert view._hero_greeting_label.y() == 30
    assert view._right_rail.y() == 0
    assert view._editorial_hero.height() < 380
    assert wardrobe_heading.mapTo(view, wardrobe_heading.rect().topLeft()).y() < 400

    view.close()
    view.deleteLater()
