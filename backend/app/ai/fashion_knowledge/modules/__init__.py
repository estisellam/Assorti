"""Built-in fashion knowledge modules."""

from app.ai.fashion_knowledge.modules.color_theory import ColorTheoryModule
from app.ai.fashion_knowledge.modules.dress_codes import DressCodesModule
from app.ai.fashion_knowledge.modules.fashion_composition import FashionCompositionModule
from app.ai.fashion_knowledge.modules.fashion_psychology import FashionPsychologyModule
from app.ai.fashion_knowledge.modules.luxury_styling import LuxuryStylingModule
from app.ai.fashion_knowledge.modules.material_pairing import MaterialPairingModule
from app.ai.fashion_knowledge.modules.occasion_rules import OccasionRulesModule
from app.ai.fashion_knowledge.modules.seasonal_dressing import SeasonalDressingModule
from app.ai.fashion_knowledge.modules.style_theory import StyleTheoryModule
from app.ai.fashion_knowledge.modules.texture_harmony import TextureHarmonyModule
from app.ai.fashion_knowledge.modules.wardrobe_balance import WardrobeBalanceModule

DEFAULT_MODULES: tuple[type, ...] = (
    ColorTheoryModule,
    StyleTheoryModule,
    TextureHarmonyModule,
    MaterialPairingModule,
    SeasonalDressingModule,
    OccasionRulesModule,
    DressCodesModule,
    LuxuryStylingModule,
    FashionCompositionModule,
    WardrobeBalanceModule,
    FashionPsychologyModule,
)

__all__ = ("DEFAULT_MODULES",)
