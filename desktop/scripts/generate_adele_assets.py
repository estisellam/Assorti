"""Generate face-centered Adèle portrait assets from desktop/resources/images/adele.png."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QPixmap

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.adele_portrait import (  # noqa: E402
    ASSETS_DIR,
    PORTRAIT_VARIANTS,
    SOURCE_PATH,
    portrait_asset_path,
    render_portrait_pixmap,
)


def main() -> int:
    app = QGuiApplication(sys.argv)
    if not SOURCE_PATH.exists():
        print(f"Missing source portrait: {SOURCE_PATH}", file=sys.stderr)
        return 1

    source = QPixmap(str(SOURCE_PATH))
    if source.isNull():
        print(f"Unable to load source portrait: {SOURCE_PATH}", file=sys.stderr)
        return 1

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for variant, pixel_size in PORTRAIT_VARIANTS.items():
        rendered = render_portrait_pixmap(source, pixel_size=pixel_size)
        output = portrait_asset_path(variant)
        if not rendered.save(str(output), "PNG"):
            print(f"Failed to write {output}", file=sys.stderr)
            return 1
        print(f"Wrote {output.name} ({pixel_size}×{pixel_size})")

    print(f"Generated {len(PORTRAIT_VARIANTS)} Adèle portrait assets in {ASSETS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
