import type { Category } from "./category";
import type { ClothingItem } from "./clothingItem";
import type { Outfit } from "./outfit";

export interface DashboardStats {
  clothingItems: number;
  outfits: number;
  favoriteItems: number;
  categories: number;
}

export interface CategorySummary {
  category: Category;
  itemCount: number;
  imagePath: string | null;
}

export interface DashboardData {
  stats: DashboardStats;
  categories: CategorySummary[];
  recentOutfits: Outfit[];
  clothingItems: ClothingItem[];
}
