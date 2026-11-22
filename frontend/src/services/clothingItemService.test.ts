import { beforeEach, describe, expect, it, vi } from "vitest";

import { http } from "./http";
import { ClothingService } from "./clothingItemService";

vi.mock("./http", () => ({ http: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

const item = { id: "item-1", name: "New item", category_id: "category-1", category_name: "Tops", is_favorite: false };

describe("ClothingService analysis API", () => {
  beforeEach(() => vi.clearAllMocks());

  it("creates the placeholder and uploads a multipart image without setting Content-Type", async () => {
    vi.mocked(http.post).mockResolvedValueOnce({ data: item }).mockResolvedValueOnce({ data: item });
    const created = await ClothingService.create({ name: "New item", category_id: "category-1", color: null, brand: null, size: null, season: null, occasion: null, image_path: null, notes: null, is_favorite: false });
    const file = new File(["image"], "garment.jpg", { type: "image/jpeg" });
    const uploaded = await ClothingService.uploadImage(created.id, file);
    expect(http.post).toHaveBeenNthCalledWith(1, "/clothing-items", expect.any(Object));
    const [url, body, config] = vi.mocked(http.post).mock.calls[1];
    expect(url).toBe("/clothing-items/item-1/image");
    expect(body).toBeInstanceOf(FormData);
    expect((body as FormData).get("image")).toHaveProperty("name", "garment.jpg");
    expect(config).toEqual({ headers: { "Content-Type": undefined } });
    expect(uploaded).toEqual(item);
  });

  it("confirms metadata and starts a reanalysis", async () => {
    vi.mocked(http.put).mockResolvedValue({ data: item });
    vi.mocked(http.post).mockResolvedValue({ data: { ...item, analysis_status: "queued" } });
    const metadata = { engine_bucket: "top", primary_color: "blue" };
    await ClothingService.confirmFashionMetadata("item-1", metadata);
    await ClothingService.reanalyze("item-1");
    expect(http.put).toHaveBeenCalledWith("/clothing-items/item-1/fashion-metadata", { fashion_metadata: metadata });
    expect(http.post).toHaveBeenCalledWith("/clothing-items/item-1/reanalyze", {});
  });
});
