import { useCallback, useEffect, useMemo, useState } from "react";

import { getCategories } from "../services/categoryService";
import { ClothingService } from "../services/clothingItemService";
import { getApiErrorMessage } from "../services/http";
import type { Category } from "../types/category";
import type {
  ClothingItem,
  ClothingItemPayload,
  ClothingItemSort,
} from "../types/clothingItem";

export interface WardrobeFiltersState {
  categoryId: string;
  season: string;
  occasion: string;
  favoritesOnly: boolean;
  sort: ClothingItemSort;
}

interface WardrobeState {
  categories: Category[];
  items: ClothingItem[];
  total: number;
  isLoading: boolean;
  error: string | null;
  createItem: (payload: ClothingItemPayload) => Promise<ClothingItem>;
  updateItem: (
    id: string,
    payload: Partial<ClothingItemPayload>,
  ) => Promise<ClothingItem>;
  uploadItemImage: (id: string, image: File) => Promise<ClothingItem>;
  deleteItem: (id: string) => Promise<void>;
  refresh: () => Promise<void>;
}

export function useWardrobeData(filters: WardrobeFiltersState): WardrobeState {
  const [categories, setCategories] = useState<Category[]>([]);
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWardrobe = useCallback(async (): Promise<void> => {
    setIsLoading(true);
    setError(null);

    try {
      const [categoryList, clothingList] = await Promise.all([
        getCategories(),
        ClothingService.list({
          category: filters.categoryId || undefined,
          season: filters.season || undefined,
          occasion: filters.occasion || undefined,
          favorites_only: filters.favoritesOnly || undefined,
          sort: filters.sort,
        }),
      ]);

      setCategories(categoryList.items);
      setItems(clothingList.items);
      setTotal(clothingList.total);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError));
    } finally {
      setIsLoading(false);
    }
  }, [
    filters.categoryId,
    filters.favoritesOnly,
    filters.occasion,
    filters.season,
    filters.sort,
  ]);

  useEffect(() => {
    let isMounted = true;

    async function guardedLoad(): Promise<void> {
      setIsLoading(true);
      setError(null);

      try {
        const [categoryList, clothingList] = await Promise.all([
          getCategories(),
          ClothingService.list({
            category: filters.categoryId || undefined,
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
        setItems(clothingList.items);
        setTotal(clothingList.total);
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
  }, [
    filters.categoryId,
    filters.favoritesOnly,
    filters.occasion,
    filters.season,
    filters.sort,
  ]);

  const createItem = useCallback(
    async (payload: ClothingItemPayload): Promise<ClothingItem> => {
      const item = await ClothingService.create(payload);
      await loadWardrobe();
      return item;
    },
    [loadWardrobe],
  );

  const updateItem = useCallback(
    async (
      id: string,
      payload: Partial<ClothingItemPayload>,
    ): Promise<ClothingItem> => {
      const item = await ClothingService.update(id, payload);
      await loadWardrobe();
      return item;
    },
    [loadWardrobe],
  );

  const deleteItem = useCallback(
    async (id: string): Promise<void> => {
      await ClothingService.delete(id);
      await loadWardrobe();
    },
    [loadWardrobe],
  );

  const uploadItemImage = useCallback(
    async (id: string, image: File): Promise<ClothingItem> => {
      const item = await ClothingService.uploadImage(id, image);
      await loadWardrobe();
      return item;
    },
    [loadWardrobe],
  );

  return useMemo(
    () => ({
      categories,
      items,
      total,
      isLoading,
      error,
      createItem,
      updateItem,
      uploadItemImage,
      deleteItem,
      refresh: loadWardrobe,
    }),
    [
      categories,
      createItem,
      deleteItem,
      error,
      isLoading,
      items,
      loadWardrobe,
      total,
      updateItem,
      uploadItemImage,
    ],
  );
}
