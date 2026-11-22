#!/usr/bin/env python3
"""Generate original, synthetic (non-photographic) garment images for the vision
classification evaluation set. Pure vector-style flat illustrations drawn with
Pillow — no photos, no third-party or copyrighted artwork, no real people.

Each entry also records the "ground truth" a human would assign, so a diagnostic
or comparison script can report accuracy instead of just raw model output.

Usage: python scripts/generate_synthetic_garments.py
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "garments"
CANVAS = (640, 800)
BACKGROUND = (245, 243, 240)


def _canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", CANVAS, BACKGROUND)
    return image, ImageDraw.Draw(image)


def denim_aline_midi_skirt() -> Image.Image:
    """The owner's reported case: medium-wash denim A-line midi skirt, button front."""
    image, draw = _canvas()
    denim = (90, 118, 150)
    stitch = (235, 225, 190)
    waistband_top, hem = 220, 650
    waist_half, hem_half = 90, 230
    draw.polygon(
        [
            (320 - waist_half, waistband_top),
            (320 + waist_half, waistband_top),
            (320 + hem_half, hem),
            (320 - hem_half, hem),
        ],
        fill=denim,
    )
    draw.rectangle((320 - waist_half - 4, waistband_top - 22, 320 + waist_half + 4, waistband_top), fill=denim)
    for y in range(waistband_top - 20, hem, 14):
        draw.line((320, y, 320, y + 6), fill=stitch, width=3)
    for offset in (-55, 55):
        draw.ellipse((320 + offset - 8, waistband_top + 30, 320 + offset + 8, waistband_top + 46), outline=stitch, width=2)
    draw.line((320 - waist_half - 4, waistband_top - 22, 320 - hem_half, hem), fill=stitch, width=2)
    draw.line((320 + waist_half + 4, waistband_top - 22, 320 + hem_half, hem), fill=stitch, width=2)
    return image


def red_floral_maxi_dress() -> Image.Image:
    image, draw = _canvas()
    red = (168, 40, 52)
    bloom = (235, 150, 165)
    draw.polygon([(260, 150), (380, 150), (420, 230), (300, 260), (240, 230)], fill=red)
    draw.polygon([(255, 230), (385, 230), (430, 700), (210, 700)], fill=red)
    for cx, cy in [(300, 300), (340, 400), (280, 480), (360, 560), (300, 630)]:
        for dx, dy in [(-14, 0), (14, 0), (0, -14), (0, 14), (0, 0)]:
            draw.ellipse((cx + dx - 10, cy + dy - 10, cx + dx + 10, cy + dy + 10), fill=bloom)
    draw.line((260, 150, 230, 230), fill=red, width=10)
    draw.line((380, 150, 410, 230), fill=red, width=10)
    return image


def black_leather_biker_jacket() -> Image.Image:
    image, draw = _canvas()
    black = (25, 25, 28)
    hardware = (195, 195, 200)
    draw.polygon([(230, 180), (410, 180), (440, 260), (420, 560), (220, 560), (200, 260)], fill=black)
    draw.polygon([(200, 260), (120, 300), (130, 480), (210, 460)], fill=black)
    draw.polygon([(440, 260), (520, 300), (510, 480), (430, 460)], fill=black)
    draw.line((300, 200, 290, 560), fill=hardware, width=4)
    for y in range(220, 560, 40):
        draw.ellipse((292, y - 5, 302, y + 5), fill=hardware)
    draw.polygon([(230, 180), (300, 230), (370, 180), (410, 220), (300, 280), (200, 220)], fill=(15, 15, 17))
    return image


def white_cotton_button_down_shirt() -> Image.Image:
    image, draw = _canvas()
    white = (250, 250, 248)
    outline = (210, 208, 200)
    draw.polygon([(250, 190), (390, 190), (410, 250), (400, 520), (240, 520), (230, 250)], outline=outline, fill=white)
    draw.polygon([(230, 250), (160, 290), (175, 440), (235, 420)], outline=outline, fill=white)
    draw.polygon([(410, 250), (480, 290), (465, 440), (405, 420)], outline=outline, fill=white)
    draw.polygon([(250, 190), (300, 225), (320, 190)], fill=outline)
    draw.polygon([(390, 190), (340, 225), (320, 190)], fill=outline)
    for y in range(240, 500, 35):
        draw.ellipse((317, y - 4, 325, y + 4), outline=outline, width=2)
    return image


def navy_wide_leg_trousers() -> Image.Image:
    image, draw = _canvas()
    navy = (32, 42, 70)
    waistband_top = 210
    draw.rectangle((255, waistband_top, 385, waistband_top + 30), fill=navy)
    draw.polygon([(255, waistband_top + 30), (320, waistband_top + 30), (340, 700), (230, 700)], fill=navy)
    draw.polygon([(320, waistband_top + 30), (385, waistband_top + 30), (410, 700), (300, 700)], fill=navy)
    return image


GARMENTS: dict[str, tuple[callable, dict[str, object]]] = {
    "denim_aline_midi_skirt": (
        denim_aline_midi_skirt,
        {
            "description": "medium-wash denim A-line midi skirt, button front",
            "expected_engine_bucket": "bottom",
            "expected_category_slug": "skirts",
            "expected_subcategory": "midi_skirt",
            "expected_primary_color": "blue",
            "expected_material": "denim",
            "expected_silhouette": "a_line",
            "expected_length": "midi",
        },
    ),
    "red_floral_maxi_dress": (
        red_floral_maxi_dress,
        {
            "description": "red maxi dress with an allover floral print",
            "expected_engine_bucket": "dress",
            "expected_category_slug": "dresses",
            "expected_subcategory": "maxi_dress",
            "expected_primary_color": "red",
            "expected_pattern": "floral",
            "expected_length": "maxi",
        },
    ),
    "black_leather_biker_jacket": (
        black_leather_biker_jacket,
        {
            "description": "black leather biker jacket with silver zip hardware",
            "expected_engine_bucket": "outer",
            "expected_category_slug": "outerwear",
            "expected_subcategory": "leather_jacket",
            "expected_primary_color": "black",
            "expected_material": "leather",
        },
    ),
    "white_cotton_button_down_shirt": (
        white_cotton_button_down_shirt,
        {
            "description": "white cotton button-down shirt with a collar",
            "expected_engine_bucket": "top",
            "expected_category_slug": "tops",
            "expected_subcategory": "shirt",
            "expected_primary_color": "white",
            "expected_material": "cotton",
        },
    ),
    "navy_wide_leg_trousers": (
        navy_wide_leg_trousers,
        {
            "description": "navy wide-leg trousers",
            "expected_engine_bucket": "bottom",
            "expected_category_slug": "bottoms",
            "expected_subcategory": "wide_leg_trousers",
            "expected_primary_color": "navy",
            "expected_silhouette": "flared",
        },
    ),
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, object]] = {}
    for name, (builder, ground_truth) in GARMENTS.items():
        image = builder()
        path = OUT_DIR / f"{name}.jpg"
        image.save(path, "JPEG", quality=90)
        manifest[name] = {"file": path.name, **ground_truth}
        print(f"wrote {path.relative_to(OUT_DIR.parents[2])}")
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"wrote {(OUT_DIR / 'manifest.json').relative_to(OUT_DIR.parents[2])}")


if __name__ == "__main__":
    main()
