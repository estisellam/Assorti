import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { ClothingItem } from "../../types/clothingItem";
import type { Outfit } from "../../types/outfit";
import { OutfitCard } from "./OutfitCard";

afterEach(cleanup);

function item(id: string, name: string): ClothingItem {
  return {
    id,
    name,
    category_id: "category-1",
    category_name: "Tops",
    color: null,
    brand: null,
    size: null,
    season: null,
    occasion: null,
    image_path: `/uploads/${id}.jpg`,
    notes: null,
    is_favorite: false,
    created_at: "2026-11-23T12:00:00Z",
    updated_at: "2026-11-23T12:00:00Z",
  };
}

const outfit: Outfit = {
  id: "outfit-1",
  name: "Sunday walk",
  description: null,
  season: "autumn",
  occasion: "casual",
  is_favorite: false,
  image_path: null,
  generated_by: null,
  source_conversation_id: null,
  style_label: null,
  color_strategy: null,
  created_at: "2026-11-23T12:00:00Z",
  updated_at: "2026-11-23T12:00:00Z",
  clothing_items: [item("a", "Knit"), item("b", "Jeans")],
};

describe("OutfitCard", () => {
  it("shows every piece and a single summary line", () => {
    render(
      <OutfitCard outfit={outfit} onDelete={() => undefined} onDuplicate={() => undefined} onEdit={() => undefined} />,
    );

    expect(screen.getByRole("img", { name: "Knit" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "Jeans" })).toBeTruthy();
    expect(screen.getByText("Casual · 2 pieces · Nov 23")).toBeTruthy();
    expect(screen.queryByText("Occasion")).toBeNull();
    expect(screen.queryByText("Season")).toBeNull();
  });
});
