import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ClothingItem } from "../../types/clothingItem";
import { WardrobeCard } from "./WardrobeCard";

afterEach(cleanup);

const item: ClothingItem = {
  id: "item-1",
  name: "Camel wool coat",
  category_id: "category-1",
  category_name: "Outerwear",
  color: "Camel",
  brand: "Max Mara",
  size: "M",
  season: "Winter",
  occasion: "Work",
  image_path: null,
  notes: null,
  is_favorite: false,
  analysis_status: "confirmed",
  review_needed: false,
  created_at: "2026-01-01",
  updated_at: "2026-01-01",
};

function renderCard(overrides: Partial<ClothingItem> = {}, handlers: Record<string, unknown> = {}) {
  const onDelete = vi.fn();
  const onEdit = vi.fn();
  const onReview = vi.fn();
  const onToggleFavorite = vi.fn();
  render(
    <WardrobeCard
      item={{ ...item, ...overrides }}
      onDelete={onDelete}
      onEdit={onEdit}
      onReview={onReview}
      onToggleFavorite={onToggleFavorite}
      {...handlers}
    />,
  );
  return { onDelete, onEdit, onReview, onToggleFavorite };
}

describe("WardrobeCard", () => {
  it("keeps Edit/Delete inside a closed ⋯ menu until opened", () => {
    renderCard();
    expect(screen.queryByRole("menuitem", { name: "Edit" })).toBeNull();
    expect(screen.queryByRole("menuitem", { name: "Delete" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: `More actions for ${item.name}` }));
    expect(screen.getByRole("menuitem", { name: "Edit" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "Delete" })).toBeTruthy();
  });

  it("calls onEdit/onDelete from the menu and closes it afterward", () => {
    const { onDelete, onEdit } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: `More actions for ${item.name}` }));

    fireEvent.click(screen.getByRole("menuitem", { name: "Edit" }));
    expect(onEdit).toHaveBeenCalledOnce();
    expect(screen.queryByRole("menuitem", { name: "Edit" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: `More actions for ${item.name}` }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalledOnce();
  });

  it("closes the menu on Escape", () => {
    renderCard();
    fireEvent.click(screen.getByRole("button", { name: `More actions for ${item.name}` }));
    expect(screen.getByRole("menu")).toBeTruthy();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("toggles the favorite button and reflects the pressed state", () => {
    const { onToggleFavorite } = renderCard({ is_favorite: false });
    const favoriteButton = screen.getByRole("button", { name: `Add ${item.name} to favorites` });
    expect(favoriteButton.getAttribute("aria-pressed")).toBe("false");

    fireEvent.click(favoriteButton);
    expect(onToggleFavorite).toHaveBeenCalledOnce();
  });

  it("shows that classification is still running instead of the placeholder category", () => {
    renderCard({ name: "New item", category_name: "Tops", analysis_status: "analyzing", review_needed: false });
    expect(screen.getByRole("status").textContent).toContain("Classifying");
    expect(screen.queryByText("Tops")).toBeNull();
    expect(screen.queryByRole("button", { name: "To review" })).toBeNull();
  });

  it("shows a clickable 'To review' badge only when review is needed", () => {
    renderCard({ review_needed: false, analysis_status: "confirmed" });
    expect(screen.queryByRole("button", { name: "To review" })).toBeNull();

    const { onReview } = renderCard({ review_needed: true });
    fireEvent.click(screen.getByRole("button", { name: "To review" }));
    expect(onReview).toHaveBeenCalledOnce();
  });
});
