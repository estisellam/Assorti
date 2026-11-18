"""Built-in fashion evaluator modules."""

from app.ai.fashion_intelligence.evaluators.color_theory import ColorTheoryEvaluator
from app.ai.fashion_intelligence.evaluators.occasion import OccasionEvaluator
from app.ai.fashion_intelligence.evaluators.outfit_balance import OutfitBalanceEvaluator
from app.ai.fashion_intelligence.evaluators.proportion import ProportionEvaluator
from app.ai.fashion_intelligence.evaluators.season import SeasonEvaluator
from app.ai.fashion_intelligence.evaluators.style_theory import StyleTheoryEvaluator
from app.ai.fashion_intelligence.evaluators.texture import TextureEvaluator
from app.ai.fashion_intelligence.evaluators.user_preference import UserPreferenceEvaluator
from app.ai.fashion_intelligence.evaluators.versatility import VersatilityEvaluator

DEFAULT_EVALUATORS: tuple[type, ...] = (
    ColorTheoryEvaluator,
    StyleTheoryEvaluator,
    TextureEvaluator,
    ProportionEvaluator,
    OccasionEvaluator,
    SeasonEvaluator,
    VersatilityEvaluator,
    OutfitBalanceEvaluator,
    UserPreferenceEvaluator,
)

__all__ = ("DEFAULT_EVALUATORS",)
