import { useEffect, useMemo, useState } from "react";

import { getCategories } from "../services/categoryService";
import { getClothingItems } from "../services/clothingItemService";
import { getApiErrorMessage } from "../services/http";
import { getOutfits } from "../services/outfitService";
import type {
  CategorySummary,
  DashboardData,
  DashboardStats,
} from "../types/dashboard";

interface DashboardState {
  data: DashboardData | null;
  isLoading: boolean;
  error: string | null;
}

export function useDashboardData(): DashboardState {
  const [data, setData] = useState<DashboardData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadDashboardData(): Promise<void> {
      setIsLoading(true);
      setError(null);

      try {
        const [categoryList, clothingItemList, outfitList] = await Promise.all([
          getCategories(),
          getClothingItems(),
          getOutfits({ sort: "newest" }),
        ]);

        if (!isMounted) {
          return;
        }

        const stats: DashboardStats = {
          clothingItems: clothingItemList.total,
          outfits: outfitList.total,
          favoriteItems: clothingItemList.items.filter((item) => item.is_favorite)
            .length,
          categories: categoryList.total,
        };

        const categories: CategorySummary[] = categoryList.items.map((category) => {
          const matchingItems = clothingItemList.items.filter(
            (item) => item.category_id === category.id,
          );

          return {
            category,
            itemCount: matchingItems.length,
            imagePath:
              matchingItems.find((item) => item.image_path)?.image_path ?? null,
          };
        });

        setData({
          stats,
          categories,
          recentOutfits: outfitList.items.slice(0, 4),
          clothingItems: clothingItemList.items,
        });
      } catch (loadError) {
        if (isMounted) {
          setError(getApiErrorMessage(loadError));
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    void loadDashboardData();

    return () => {
      isMounted = false;
    };
  }, []);

  return useMemo(
    () => ({
      data,
      isLoading,
      error,
    }),
    [data, error, isLoading],
  );
}
