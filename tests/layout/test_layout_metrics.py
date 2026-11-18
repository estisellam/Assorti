"""Spec mirror of mobile/src/layout/layoutMetrics.ts — keep in sync."""

LAYOUT = {
    "compact_max": 360,
    "wide_min": 428,
    "tablet_min": 768,
    "min_tile": 152,
    "max_columns": 4,
    "min_columns": 2,
    "form_max": 440,
    "content_max": 720,
    "chat_bubble_max": 420,
}


def screen_padding(width: int) -> int:
    if width >= LAYOUT["tablet_min"]:
        return 24
    if width >= LAYOUT["wide_min"]:
        return 20
    return 16


def wardrobe_columns(available_width: int, gap: int = 12) -> int:
    inner = max(0, available_width)
    columns = (inner + gap) // (LAYOUT["min_tile"] + gap)
    return min(LAYOUT["max_columns"], max(LAYOUT["min_columns"], columns or LAYOUT["min_columns"]))


def chat_bubble_max(width: int) -> int:
    padding = screen_padding(width)
    usable = max(0, width - padding * 2)
    return min(LAYOUT["chat_bubble_max"], round(usable * 0.86))


def test_layout_widths() -> None:
    samples = (320, 360, 375, 390, 430, 768)
    for width in samples:
        padding = screen_padding(width)
        columns = wardrobe_columns(width - padding * 2)
        assert LAYOUT["min_columns"] <= columns <= LAYOUT["max_columns"]
        assert chat_bubble_max(width) <= LAYOUT["chat_bubble_max"]
        assert min(width, LAYOUT["form_max"]) <= LAYOUT["form_max"]
        assert min(width, LAYOUT["content_max"]) <= LAYOUT["content_max"]
    assert screen_padding(320) == 16
    assert screen_padding(430) == 20
    assert screen_padding(768) == 24
    assert wardrobe_columns(320) == 2
    assert wardrobe_columns(768) >= 3
