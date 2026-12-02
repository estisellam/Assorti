import { useCallback, useEffect, useMemo, useState } from "react";

import { finishGarmentAnalysis } from "../services/backgroundAnalysis";
import { getCategories } from "../services/categoryService";
import { ClothingService } from "../services/clothingItemService";
import { getApiErrorMessage } from "../services/http";
import type { Category } from "../types/category";
import type {
  ClothingItem,
  ClothingItemImageCrop,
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
  updateItem: (id: string, payload: Partial<ClothingItemPayload>) => Promise<ClothingItem>;
  uploadItemImage: (id: string, image: File) => Promise<ClothingItem>;
  removeItemImage: (id: string) => Promise<ClothingItem>;
  updateItemImageCrop: (id: string, crop: ClothingItemImageCrop | null) => Promise<ClothingItem>;
  confirmFashionMetadata: (id: string, metadata: NonNullable<ClothingItem["fashion_metadata"]>) => Promise<ClothingItem>;
  reanalyzeItem: (id: string) => Promise<ClothingItem>;
  deleteItem: (id: string) => Promise<void>;
  refresh: () => Promise<void>;
}

export function useWardrobeData(filters: WardrobeFiltersState): WardrobeState {
  const [categories, setCategories] = useState<Category[]>([]);
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const isAnalyzing = items.some((item) => ["queued", "analyzing"].includes(item.analysis_status ?? ""));

  const listParams = useMemo(() => ({
    category: filters.categoryId || undefined,
    season: filters.season || undefined,
    occasion: filters.occasion || undefined,
    favorites_only: filters.favoritesOnly || undefined,
    sort: filters.sort,
  }), [filters.categoryId, filters.favoritesOnly, filters.occasion, filters.season, filters.sort]);

  const loadWardrobe = useCallback(async (): Promise<void> => {
    setIsLoading(true);
    setError(null);
    try {
      const [categoryList, clothingList] = await Promise.all([getCategories(), ClothingService.list(listParams)]);
      setCategories(categoryList.items);
      setItems(clothingList.items);
      setTotal(clothingList.total);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError));
    } finally {
      setIsLoading(false);
    }
  }, [listParams]);

  useEffect(() => { void loadWardrobe(); }, [loadWardrobe]);

  useEffect(() => {
    if (!isAnalyzing) return undefined;
    let active = true;
    const timer = window.setInterval(() => {
      void ClothingService.list(listParams).then((response) => {
        if (active) {
          setItems(response.items);
          setTotal(response.total);
        }
      }).catch(() => undefined);
    }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [isAnalyzing, listParams]);

  const createItem = useCallback(async (payload: ClothingItemPayload) => {
    const item = await ClothingService.create(payload);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const updateItem = useCallback(async (id: string, payload: Partial<ClothingItemPayload>) => {
    const item = await ClothingService.update(id, payload);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const uploadItemImage = useCallback(async (id: string, image: File) => {
    const item = await ClothingService.uploadImage(id, image);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const removeItemImage = useCallback(async (id: string) => {
    const item = await ClothingService.removeImage(id);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const updateItemImageCrop = useCallback(async (id: string, crop: ClothingItemImageCrop | null) => {
    const item = await ClothingService.updateImageCrop(id, crop);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const confirmFashionMetadata = useCallback(async (id: string, metadata: NonNullable<ClothingItem["fashion_metadata"]>) => {
    const item = await ClothingService.confirmFashionMetadata(id, metadata);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const reanalyzeItem = useCallback(async (id: string) => {
    const item = await ClothingService.reanalyze(id);
    await loadWardrobe();
    return item;
  }, [loadWardrobe]);
  const deleteItem = useCallback(async (id: string) => {
    await ClothingService.delete(id);
    finishGarmentAnalysis(id);
    await loadWardrobe();
  }, [loadWardrobe]);

  return useMemo(() => ({
    categories, items, total, isLoading, error, createItem, updateItem, uploadItemImage,
    removeItemImage, updateItemImageCrop,
    confirmFashionMetadata, reanalyzeItem, deleteItem, refresh: loadWardrobe,
  }), [categories, items, total, isLoading, error, createItem, updateItem, uploadItemImage,
    removeItemImage, updateItemImageCrop,
    confirmFashionMetadata, reanalyzeItem, deleteItem, loadWardrobe]);
}
