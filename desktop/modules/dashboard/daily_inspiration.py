"""Daily fashion inspiration copy for the dashboard."""

from __future__ import annotations

import hashlib
from datetime import date

_DAILY_INSPIRATIONS: tuple[str, ...] = (
    "Quiet neutrals feel strongest when one accessory carries the tone.",
    "A capsule wardrobe works best when every piece can anchor at least three looks.",
    "For spring, layer lighter textures before adding color — it keeps the outfit refined.",
    "If black dominates your closet, ivory or camel shoes will instantly soften the palette.",
    "When in doubt, repeat a silhouette you love and swap the shoe to change the mood.",
    "One statement piece is enough — let the rest of the look stay calm and considered.",
    "Evening outfits feel more polished when fabric texture, not logo, does the talking.",
    "Build around your best-fitting category first — confidence always reads as luxury.",
    "For work, match your shoe formality to your outermost layer, not your top.",
    "Seasonal dressing is easier when you edit by fabric weight before color.",
)


def daily_inspiration_for(*, user_seed: str, on_date: date | None = None) -> str:
    """Return a stable fashion tip for the given day and user."""
    active_date = on_date or date.today()
    seed = f"{user_seed}:{active_date.isoformat()}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    index = int(digest, 16) % len(_DAILY_INSPIRATIONS)
    return _DAILY_INSPIRATIONS[index]
