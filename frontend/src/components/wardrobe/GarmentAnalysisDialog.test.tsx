import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ClothingItem } from "../../types/clothingItem";
import { GarmentAnalysisDialog } from "./GarmentAnalysisDialog";

afterEach(cleanup);

const suggested = {
  id: "item-1", name: "New item", category_id: "category-1", category_name: "Tops", image_path: null,
  color: null, brand: null, size: null, season: null, occasion: null, notes: null,
  is_favorite: false, created_at: "2026-01-01", updated_at: "2026-01-01", analysis_status: "pending_review", review_needed: true,
  fashion_metadata: { engine_bucket: "top", subcategory: "blouse", primary_color: "blue", pattern: "solid", material: "cotton", fit: "regular", suitable_seasons: ["summer"], occasions: ["work"], field_confidence: { primary_color: 0.91 } },
} satisfies ClothingItem;

function renderDialog(item: ClothingItem, items = [item], handlers = {}) {
  return render(<GarmentAnalysisDialog item={item} items={items} onClose={vi.fn()} onConfirm={vi.fn().mockResolvedValue(undefined)} onReanalyze={vi.fn().mockResolvedValue(undefined)} onDelete={vi.fn().mockResolvedValue(undefined)} {...handlers} />);
}

describe("GarmentAnalysisDialog", () => {
  it("moves from queued to review and confirms edited suggestions", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const { rerender } = renderDialog({ ...suggested, analysis_status: "queued", fashion_metadata: null }, undefined, { onConfirm });
    expect(screen.getByText(/queued for analysis/)).toBeTruthy();
    expect(screen.getByText(/continues in the background/)).toBeTruthy();
    rerender(<GarmentAnalysisDialog item={suggested} items={[suggested]} onClose={vi.fn()} onConfirm={onConfirm} onReanalyze={vi.fn()} onDelete={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Primary color"), { target: { value: "red" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm and save" }));
    expect(await screen.findByText("Garment details saved to your wardrobe.")).toBeTruthy();
    expect(onConfirm).toHaveBeenCalledWith(suggested, expect.objectContaining({ primary_color: "red" }));
  });

  it("shows a failure message and offers retry", () => {
    const onReanalyze = vi.fn().mockResolvedValue(undefined);
    renderDialog({ ...suggested, analysis_status: "failed", analysis_failed: true }, undefined, { onReanalyze });
    expect(screen.getByText(/could not analyze this image/i)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry analysis" }));
    expect(onReanalyze).toHaveBeenCalled();
  });

  it("blocks scene review and asks for one garment", () => {
    renderDialog({ ...suggested, analysis_status: "scene_review", fashion_metadata: { scene_type: "worn_outfit" } });
    expect(screen.getByText(/multiple garments or a person wearing an outfit/i)).toBeTruthy();
  });

  it("shows a possible duplicate and lets the owner keep the new item", () => {
    const duplicate = { ...suggested, id: "item-2", name: "Blue blouse" };
    renderDialog({ ...suggested, fashion_metadata: { ...suggested.fashion_metadata, possible_duplicate_item_id: "item-2" } }, [suggested, duplicate]);
    expect(screen.getByText("Blue blouse · Tops")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Keep anyway" }));
    expect(screen.getByText(/check the suggested details/i)).toBeTruthy();
  });

  it("toggles secondary colors through the compact chip picker and includes it on confirm", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    renderDialog(suggested, undefined, { onConfirm });
    const chip = screen.getByRole("button", { name: "Navy" });
    expect(chip.getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(chip);
    expect(chip.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Confirm and save" }));
    expect(await screen.findByText("Garment details saved to your wardrobe.")).toBeTruthy();
    expect(onConfirm).toHaveBeenCalledWith(suggested, expect.objectContaining({ secondary_colors: ["navy"] }));
  });

  it("pre-fills and lets the owner edit silhouette, style and formality", () => {
    const withTaxonomy = {
      ...suggested,
      fashion_metadata: {
        ...suggested.fashion_metadata,
        silhouette: "a_line",
        style_profiles: [{ value: "old money", confidence: 0.6 }],
        formality_score: 5,
      },
    };
    renderDialog(withTaxonomy);
    expect((screen.getByLabelText("Silhouette") as HTMLSelectElement).value).toBe("a_line");
    expect((screen.getByLabelText("Style") as HTMLSelectElement).value).toBe("old_money");
    expect((screen.getByLabelText("Formality") as HTMLSelectElement).value).toBe("5");
    fireEvent.change(screen.getByLabelText("Style"), { target: { value: "minimalist" } });
    expect((screen.getByLabelText("Style") as HTMLSelectElement).value).toBe("minimalist");
  });

  it("does not show Silhouette for buckets where it does not apply", () => {
    renderDialog({ ...suggested, fashion_metadata: { ...suggested.fashion_metadata, engine_bucket: "bag" } });
    expect(screen.queryByLabelText("Silhouette")).toBeNull();
  });

  it("shows an Add a photo placeholder and no Adjust/Remove actions when there is no image", () => {
    renderDialog({ ...suggested, image_path: null });
    expect(screen.getByText("Add a photo")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Add photo" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Adjust photo" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove photo" })).toBeNull();
  });

  it("confirms before removing a photo, and calls onRemovePhoto", async () => {
    const onRemovePhoto = vi.fn().mockResolvedValue(undefined);
    renderDialog({ ...suggested, image_path: "/uploads/garment.jpg" }, undefined, { onRemovePhoto });

    fireEvent.click(screen.getByRole("button", { name: "Remove photo" }));
    expect(screen.getByText("Remove this photo?")).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: "Remove photo" })[1]);

    expect(onRemovePhoto).toHaveBeenCalledWith(expect.objectContaining({ id: suggested.id }));
  });

  it("replacing a photo passes the selected file to onReplacePhoto", () => {
    const onReplacePhoto = vi.fn().mockResolvedValue(undefined);
    renderDialog({ ...suggested, image_path: "/uploads/garment.jpg" }, undefined, { onReplacePhoto });

    const file = new File(["data"], "new-photo.jpg", { type: "image/jpeg" });
    const input = document.querySelector("input[type='file']") as HTMLInputElement;
    fireEvent.change(input, { target: { files: [file] } });

    expect(onReplacePhoto).toHaveBeenCalledWith(expect.objectContaining({ id: suggested.id }), file);
  });
});
