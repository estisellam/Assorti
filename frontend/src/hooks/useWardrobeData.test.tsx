import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useWardrobeData, type WardrobeFiltersState } from "./useWardrobeData";
import { ClothingService } from "../services/clothingItemService";
import { getCategories } from "../services/categoryService";
import type { ClothingItem } from "../types/clothingItem";

vi.mock("../services/clothingItemService", () => ({ ClothingService: { list: vi.fn(), create: vi.fn(), update: vi.fn(), uploadImage: vi.fn(), confirmFashionMetadata: vi.fn(), reanalyze: vi.fn(), delete: vi.fn() } }));
vi.mock("../services/categoryService", () => ({ getCategories: vi.fn() }));
vi.mock("../services/http", () => ({ getApiErrorMessage: () => "API error" }));

const filters: WardrobeFiltersState = { categoryId: "", season: "", occasion: "", favoritesOnly: false, sort: "newest" };
const queued: ClothingItem = { id: "item-1", name: "New item", category_id: "category-1", category_name: "Tops", color: null, brand: null, size: null, season: null, occasion: null, image_path: null, notes: null, is_favorite: false, created_at: "2026-01-01", updated_at: "2026-01-01", analysis_status: "queued" };

afterEach(() => { vi.restoreAllMocks(); vi.clearAllMocks(); });

describe("wardrobe analysis polling", () => {
  it("starts a five-second list poll only for queued work, stops when complete and cleans up on unmount", async () => {
    vi.mocked(getCategories).mockResolvedValue({ items: [], total: 0 });
    vi.mocked(ClothingService.list).mockResolvedValueOnce({ items: [queued], total: 1 }).mockResolvedValueOnce({ items: [{ ...queued, analysis_status: "pending_review" }], total: 1 });
    const setIntervalSpy = vi.spyOn(window, "setInterval").mockReturnValue(123 as unknown as number);
    const clearIntervalSpy = vi.spyOn(window, "clearInterval").mockImplementation(() => undefined);
    const { result, unmount } = renderHook(() => useWardrobeData(filters));
    await act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); });
    expect(ClothingService.list).toHaveBeenCalledTimes(1);
    expect(result.current.items[0]?.analysis_status).toBe("queued");
    const pollCall = setIntervalSpy.mock.calls.find(([, delay]) => delay === 5000);
    expect(pollCall).toBeDefined();
    const poll = pollCall?.[0] as () => void;
    await act(async () => { poll(); await Promise.resolve(); await Promise.resolve(); });
    expect(ClothingService.list).toHaveBeenCalledTimes(2);
    expect(result.current.items[0]?.analysis_status).toBe("pending_review");
    expect(clearIntervalSpy).toHaveBeenCalled();
    expect(ClothingService.list).toHaveBeenCalledTimes(2);
    unmount();
  });

  it("does not start polling when the initial list has no queued or analyzing items", async () => {
    vi.mocked(getCategories).mockResolvedValue({ items: [], total: 0 });
    vi.mocked(ClothingService.list).mockResolvedValue({ items: [{ ...queued, analysis_status: "confirmed" }], total: 1 });
    const { unmount } = renderHook(() => useWardrobeData(filters));
    await waitFor(() => expect(ClothingService.list).toHaveBeenCalledTimes(1));
    unmount();
    expect(ClothingService.list).toHaveBeenCalledTimes(1);
  });
});
