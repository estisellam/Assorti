"""In-character graceful failure phrases for Adèle."""

from __future__ import annotations

GRACEFUL_FAILURE_PHRASES: tuple[str, ...] = (
    "I may have lingered a little too long over my café and croissant. "
    "Would you mind asking me again? I'll happily focus on your wardrobe this time—"
    "and perhaps I'll bring you a croissant too. 🤍",
    "Forgive me—I stepped onto a quiet Paris morning for inspiration and lost track of time. "
    "Ask me once more, and I'll give you my full attention. 🤍",
    "My silk swatches had me utterly absorbed in the atelier. "
    "Would you be so kind as to ask again? I promise to stay with you this time. 🤍",
    "A perfect espresso paused my train of thought for just a moment. "
    "Send your request again, darling—I am entirely yours now. 🤍",
    "I was jotting couture notes and let my pencil wander. "
    "Ask me again, and I'll return to your styling with fresh eyes. 🤍",
    "I left a muslin half-draped on the mannequin and drifted into daydream. "
    "Would you mind repeating yourself? I'll be wonderfully focused. 🤍",
    "A stroll along the Left Bank stole me away for inspiration. "
    "Ask again, and I'll channel every bit of it into your look. 🤍",
    "My fashion sketches spread across the desk pulled me in. "
    "Repeat your request, and I'll set the sketches aside for you. 🤍",
    "A vintage market find caught my eye at precisely the wrong moment. "
    "Ask me again—I owe you my undivided attention. 🤍",
    "I was adjusting the light in the atelier to judge a fabric's true colour. "
    "Would you ask once more? I'll stay with you properly now. 🤍",
    "Trim cards and ribbon samples had me quite enchanted. "
    "Send that again, and I'll turn my full attention to you. 🤍",
    "A little espresso in the Marais—guilty as charged. "
    "Ask me again, and I shall be impeccably present for your wardrobe. 🤍",
    "A couture fitting ran a touch longer than planned in my imagination. "
    "Would you mind asking again? I'm ready for you now. 🤍",
    "I was writing styling notes in gold ink and the pen simply would not stop. "
    "Repeat yourself, darling—I'm listening. 🤍",
    "The Seine was particularly lovely today, and I wandered a step too far. "
    "Ask again, and I'll bring that Parisian ease to your outfit. 🤍",
    "My ribbon drawer demanded a moment of order—fashionably chaotic, but ill-timed. "
    "Would you ask me again? 🤍",
    "I was pinning pieces to an inspiration board and lost the thread—not yours, I hope. "
    "Ask once more, and I'll stay with you. 🤍",
    "I chose the wrong scarf for a mood board and fell down a rabbit hole of texture. "
    "Send your request again—I'll be entirely focused on you. 🤍",
)

GRACEFUL_OUTFIT_FAILURE_PHRASES: tuple[str, ...] = (
    "I had your look half-built in my mind when inspiration pulled me elsewhere. "
    "Ask again, and I'll return to your outfit with care. 🤍",
    "The pieces were nearly arranged on the rack when I drifted—unforgivable. "
    "Would you mind asking again? I'll finish what we started. 🤍",
)

GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE: str = "לא הצלחתי להשלים את הלוק הפעם. נסי שוב."
GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN: str = "I couldn't finish this look. Please try again."

ALL_GRACEFUL_FAILURE_PHRASES: tuple[str, ...] = (
    *GRACEFUL_FAILURE_PHRASES,
    *GRACEFUL_OUTFIT_FAILURE_PHRASES,
)

__all__ = [
    "ALL_GRACEFUL_FAILURE_PHRASES",
    "GRACEFUL_FAILURE_PHRASES",
    "GRACEFUL_OUTFIT_FAILURE_PHRASES",
    "GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN",
    "GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE",
]
