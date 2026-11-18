from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class LayerRole(str, Enum):
    BASE = "base"
    MID = "mid"
    OUTER = "outer"
    ACCESSORY = "accessory"


class GarmentVisionAnalysis(BaseModel):
    category: str = Field(..., description="Main category (e.g., top, bottom, dress, outerwear, shoes, bag)")
    subcategory: Optional[str] = Field(None, description="Subcategory (e.g., blazer, t-shirt, trousers, maxi_dress)")
    primary_color: str = Field(..., description="Dominant color name (e.g., navy_blue, cream, burgundy)")
    secondary_colors: List[str] = Field(default_factory=list, description="Secondary or accent colors")
    color_temperature: str = Field("neutral", description="warm, cool, or neutral")
    fabric: Optional[str] = Field(None, description="Estimated fabric (e.g., linen, denim, silk, cotton, wool, leather)")
    texture: str = Field("matte", description="Texture feel: matte, glossy, textured, sheer, smooth")
    silhouette: str = Field("regular", description="Cut/Fit: fitted, slim, regular, loose, oversized, structured")
    formality_score: int = Field(5, ge=1, le=10, description="Formality rating between 1 (ultra-casual/loungewear) and 10 (black-tie)")
    seasons: List[str] = Field(default_factory=lambda: ["all_season"], description="Applicable seasons: summer, winter, spring, fall, all_season")
    style_tags: List[str] = Field(default_factory=list, description="Style tags: classic, minimalist, streetwear, old_money, romantic, etc.")
    is_statement_piece: bool = Field(False, description="True if the item has bold patterns/colors, False if neutral/quiet")
    layer_role: LayerRole = Field(LayerRole.BASE, description="Layering position: base, mid, outer, or accessory")