"""Generate platform icon assets from desktop/resources/images/app.png."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover - developer utility
    raise SystemExit(
        "Pillow is required to generate app.ico. Install with: pip install pillow"
    ) from exc

IMAGES_DIR = Path(__file__).resolve().parents[1] / "resources" / "images"
SOURCE_PNG = IMAGES_DIR / "app.png"
OUTPUT_ICO = IMAGES_DIR / "app.ico"
OUTPUT_ICNS = IMAGES_DIR / "app.icns"
MASTER_SIZE = 1024
SAFE_ZONE_RATIO = 0.72
ICO_SIZES: tuple[tuple[int, int], ...] = (
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
)


def _detect_logo_bbox(image: Image.Image) -> tuple[int, int, int, int]:
    """Return the bounding box of the visible logo mark (rose-gold A)."""
    pixels = image.load()
    width, height = image.size
    min_x, min_y = width, height
    max_x, max_y = 0, 0
    found = False

    for y in range(height):
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            if alpha < 16:
                continue
            if red > 60 and red > blue + 15:
                found = True
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)

    if not found:
        return image.getbbox() or (0, 0, width - 1, height - 1)
    return min_x, min_y, max_x, max_y


def normalize_icon_source(source: Image.Image) -> Image.Image:
    """Crop, square, and inset the logo to standard desktop icon proportions."""
    rgba = source.convert("RGBA")
    left, top, right, bottom = _detect_logo_bbox(rgba)
    logo = rgba.crop((left, top, right + 1, bottom + 1))

    pad_x = int(logo.width * 0.06)
    pad_y = int(logo.height * 0.06)
    square_side = max(logo.width + pad_x * 2, logo.height + pad_y * 2)
    squared = Image.new("RGBA", (square_side, square_side), (0, 0, 0, 255))
    offset_x = (square_side - logo.width) // 2
    offset_y = (square_side - logo.height) // 2
    squared.paste(logo, (offset_x, offset_y), logo)

    target_side = int(MASTER_SIZE * SAFE_ZONE_RATIO)
    scale = target_side / max(squared.size)
    scaled_size = (
        max(1, int(squared.width * scale)),
        max(1, int(squared.height * scale)),
    )
    scaled = squared.resize(scaled_size, Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (MASTER_SIZE, MASTER_SIZE), (0, 0, 0, 255))
    paste_x = (MASTER_SIZE - scaled.width) // 2
    paste_y = (MASTER_SIZE - scaled.height) // 2
    canvas.paste(scaled, (paste_x, paste_y), scaled)
    return canvas


def generate_ico(master: Image.Image) -> None:
    master.save(OUTPUT_ICO, format="ICO", sizes=list(ICO_SIZES))


def generate_icns(master: Image.Image) -> None:
    if sys.platform != "darwin":
        return

    iconset_dir = IMAGES_DIR / "app.iconset"
    if iconset_dir.exists():
        shutil.rmtree(iconset_dir)
    iconset_dir.mkdir()

    for size in (16, 32, 128, 256, 512):
        base = iconset_dir / f"icon_{size}x{size}.png"
        retina = iconset_dir / f"icon_{size}x{size}@2x.png"
        master.resize((size, size), Image.Resampling.LANCZOS).save(base)
        master.resize((size * 2, size * 2), Image.Resampling.LANCZOS).save(retina)

    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(OUTPUT_ICNS)],
        check=True,
    )
    shutil.rmtree(iconset_dir)


def write_runtime_png(master: Image.Image) -> None:
    """Refresh the PNG fallback used on Linux and as a bundled resource."""
    master.save(SOURCE_PNG, format="PNG", optimize=True)


def main() -> None:
    if not SOURCE_PNG.exists():
        raise SystemExit(f"Missing source icon: {SOURCE_PNG}")

    source = Image.open(SOURCE_PNG)
    if source.size == (MASTER_SIZE, MASTER_SIZE):
        master = source.convert("RGBA")
    else:
        master = normalize_icon_source(source)
        write_runtime_png(master)
    generate_ico(master)
    generate_icns(master)
    generated = [OUTPUT_ICO.name, SOURCE_PNG.name]
    if OUTPUT_ICNS.exists():
        generated.append(OUTPUT_ICNS.name)
    print(f"Generated {', '.join(generated)}")


if __name__ == "__main__":
    main()
