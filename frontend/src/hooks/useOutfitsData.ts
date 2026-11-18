import { useCallback, useEffect, useMemo, useState } from "react";

import { getCategories } from "../services/categoryService";
import { getClothingItems } from "../services/clothingItemService";
import { getApiErrorMessage } from "../services/http";
import { OutfitService } from "../services/outfitService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";
import type { Outfit, OutfitPayload, OutfitSort } from "../types/outfit";

export interface OutfitsFiltersState {
  season: string;
  occasion: string;
  favoritesOnly: boolean;
  sort: OutfitSort;
}

interface OutfitsState {
  categories: Category[];
  clothingItems: ClothingItem[];
  error: string | null;
  isLoading: boolean;
  outfits: Outfit[];
  total: number;
  createOutfit: (payload: OutfitPayload) => Promise<Outfit>;
  updateOutfit: (id: string, payload: Partial<OutfitPayload>) => Promise<Outfit>;
  deleteOutfit: (id: string) => Promise<void>;
  duplicateOutfit: (outfit: Outfit) => Promise<Outfit>;
  refresh: () => Promise<void>;
}

export function useOutfitsData(filters: OutfitsFiltersState): OutfitsState {
  const [categories, setCategories] = useState<Category[]>([]);
  const [clothingItems, setClothingItems] = useState<ClothingItem[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOutfits = useCallback(async (): Promise<void> => {
    setIsLoading(true);
    setError(null);

    try {
      const [categoryList, clothingList, outfitList] = await Promise.all([
        getCategories(),
        getClothingItems(),
        OutfitService.list({
          season: filters.season || undefined,
          occasion: filters.occasion || undefined,
          favorites_only: filters.favoritesOnly || undefined,
          sort: filters.sort,
        }),
      ]);

      setCategories(categoryList.items);
      setClothingItems(clothingList.items);
      setOutfits(outfitList.items);
      setTotal(outfitList.total);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError));
    } finally {
      setIsLoading(false);
    }
  }, [filters.favoritesOnly, filters.occasion, filters.season, filters.sort]);

  useEffect(() => {
    let isMounted = true;

    async function guardedLoad(): Promise<void> {
      setIsLoading(true);
      setError(null);

      try {
        const [categoryList, clothingList, outfitList] = await Promise.all([
          getCategories(),
          getClothingItems(),
          OutfitService.list({
            season: filters.season || undefined,
            occasion: filters.occasion || undefined,
            favorites_only: filters.favoritesOnly || undefined,
            sort: filters.sort,
          }),
        ]);

        if (!isMounted) {
          return;
        }

        setCategories(categoryList.items);
        setClothingItems(clothingList.items);
        setOutfits(outfitList.items);
        setTotal(outfitList.total);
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

    void guardedLoad();

    return () => {
      isMounted = false;
    };
  }, [filters.favoritesOnly, filters.occasion, filters.season, filters.sort]);

  const createOutfit = useCallback(
    async (payload: OutfitPayload): Promise<Outfit> => {
      const outfit = await OutfitService.create(payload);
      await loadOutfits();
      return outfit;
    },
    [loadOutfits],
  );

  const updateOutfit = useCallback(
    async (id: string, payload: Partial<OutfitPayload>): Promise<Outfit> => {
      const outfit = await OutfitService.update(id, payload);
      await loadOutfits();
      return outfit;
    },
    [loadOutfits],
  );

  const deleteOutfit = useCallback(
    async (id: string): Promise<void> => {
      await OutfitService.delete(id);
      await loadOutfits();
    },
    [loadOutfits],
  );

  const duplicateOutfit = useCallback(
    async (outfit: Outfit): Promise<Outfit> => {
      const copy = await OutfitService.create({
        description: outfit.description,
        image_path: outfit.image_path,
        is_favorite: outfit.is_favorite,
        name: `${outfit.name} (Copy)`,
        occasion: outfit.occasion,
        season: outfit.season,
      });
      await loadOutfits();
      return copy;
    },
    [loadOutfits],
  );

  return useMemo(
    () => ({
      categories,
      clothingItems,
      createOutfit,
      deleteOutfit,
      duplicateOutfit,
      error,
      isLoading,
      outfits,
      refresh: loadOutfits,
      total,
      updateOutfit,
    }),
    [
      categories,
      clothingItems,
      createOutfit,
      deleteOutfit,
      duplicateOutfit,
      error,
      isLoading,
      loadOutfits,
      outfits,
      total,
      updateOutfit,
    ],
  );
}
