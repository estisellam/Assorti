import { useEffect, useMemo, useState } from "react";

import { getApiErrorMessage } from "../services/http";
import { getProfileSnapshot } from "../services/profileService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";
import type { Outfit } from "../types/outfit";
import type { User } from "../types/auth";

export interface ProfileStats {
  favoriteItems: number;
  mostUsedCategory: string;
  recentlyAdded: number;
  totalItems: number;
  totalOutfits: number;
}

export interface RecentActivityItem {
  id: string;
  label: string;
  meta: string;
  timestamp: string;
  type: "clothing" | "outfit";
}

interface ProfileData {
  categories: Category[];
  clothingItems: ClothingItem[];
  error: string | null;
  isLoading: boolean;
  outfits: Outfit[];
  recentActivity: RecentActivityItem[];
  stats: ProfileStats;
  user: User | null;
}

const emptyStats: ProfileStats = {
  favoriteItems: 0,
  mostUsedCategory: "None yet",
  recentlyAdded: 0,
  totalItems: 0,
  totalOutfits: 0,
};

function getMostUsedCategory(items: ClothingItem[]): string {
  const counts = new Map<string, number>();

  items.forEach((item) => {
    const category = item.category_name || "Uncategorized";
    counts.set(category, (counts.get(category) ?? 0) + 1);
  });

  return (
    Array.from(counts.entries()).sort((a, b) => b[1] - a[1])[0]?.[0] ?? "None yet"
  );
}

function getRecentActivity(
  clothingItems: ClothingItem[],
  outfits: Outfit[],
): RecentActivityItem[] {
  return [
    ...clothingItems.map((item) => ({
      id: item.id,
      label: item.name,
      meta: item.category_name || "Clothing item",
      timestamp: item.created_at,
      type: "clothing" as const,
    })),
    ...outfits.map((outfit) => ({
      id: outfit.id,
      label: outfit.name,
      meta: outfit.occasion || "Outfit",
      timestamp: outfit.created_at,
      type: "outfit" as const,
    })),
  ]
    .sort(
      (a, b) =>
        new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime(),
    )
    .slice(0, 6);
}

export function useProfileData(): ProfileData {
  const [user, setUser] = useState<User | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [clothingItems, setClothingItems] = useState<ClothingItem[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadProfile(): Promise<void> {
      setIsLoading(true);
      setError(null);

      try {
        const snapshot = await getProfileSnapshot();

        if (!isMounted) {
          return;
        }

        setUser(snapshot.user);
        setCategories(snapshot.categories);
        setClothingItems(snapshot.clothingItems);
        setOutfits(snapshot.outfits);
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

    void loadProfile();

    return () => {
      isMounted = false;
    };
  }, []);

  const stats = useMemo<ProfileStats>(
    () => ({
      favoriteItems: clothingItems.filter((item) => item.is_favorite).length,
      mostUsedCategory: getMostUsedCategory(clothingItems),
      recentlyAdded: clothingItems.filter((item) => {
        const createdAt = new Date(item.created_at).getTime();
        const thirtyDaysAgo = Date.now() - 30 * 24 * 60 * 60 * 1000;
        return createdAt >= thirtyDaysAgo;
      }).length,
      totalItems: clothingItems.length,
      totalOutfits: outfits.length,
    }),
    [clothingItems, outfits.length],
  );

  const recentActivity = useMemo(
    () => getRecentActivity(clothingItems, outfits),
    [clothingItems, outfits],
  );

  return {
    categories,
    clothingItems,
    error,
    isLoading,
    outfits,
    recentActivity,
    stats,
    user,
  };
}
