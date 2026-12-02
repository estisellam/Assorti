import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { ClothingItem } from "../../types/clothingItem";
import { WardrobeCard } from "../wardrobe/WardrobeCard";
import { GarmentFrame } from "./GarmentFrame";

const globalCss = readFileSync(join(__dirname, "../../styles/global.css"), "utf8");

beforeEach(() => {
  const style = document.createElement("style");
  style.setAttribute("data-testid", "garment-photo-css");
  style.textContent = globalCss;
  document.head.appendChild(style);
});

afterEach(() => {
  cleanup();
  document.documentElement.removeAttribute("data-theme");
  document.querySelector("[data-testid='garment-photo-css']")?.remove();
});

function blendMode(name: string): string {
  return getComputedStyle(screen.getByRole("img", { name })).mixBlendMode;
}

describe("garment photo blend", () => {
  it("multiplies the photo into the tile in day mode", () => {
    document.documentElement.setAttribute("data-theme", "day");
    render(<GarmentFrame imageUrl="https://example.com/coat.jpg" name="Camel coat" />);

    expect(blendMode("Camel coat")).toBe("multiply");
  });

  it("leaves the photo unblended in evening mode", () => {
    document.documentElement.setAttribute("data-theme", "evening");
    render(<GarmentFrame imageUrl="https://example.com/coat.jpg" name="Camel coat" />);

    expect(blendMode("Camel coat")).toBe("normal");
  });

  it("turns multiply off for system dark unless Day is forced", () => {
    expect(globalCss).toMatch(
      /@media \(prefers-color-scheme: dark\)\s*\{[^}]*:root:not\(\[data-theme="day"\]\) \.garmentPhoto\s*\{\s*mix-blend-mode:\s*normal;/,
    );
  });

  it("uses the same blend class on wardrobe grid photos", () => {
    const item = {
      id: "item-1",
      name: "Camel wool coat",
      category_id: "category-1",
      category_name: "Outerwear",
      color: "Camel",
      brand: null,
      size: null,
      season: null,
      occasion: null,
      image_path: "https://example.com/coat.jpg",
      notes: null,
      is_favorite: false,
      analysis_status: "confirmed",
      review_needed: false,
      created_at: "2026-01-01",
      updated_at: "2026-01-01",
    } satisfies ClothingItem;

    render(
      <WardrobeCard
        item={item}
        onDelete={() => undefined}
        onEdit={() => undefined}
        onReview={() => undefined}
        onToggleFavorite={() => undefined}
      />,
    );

    expect(screen.getByRole("img", { name: item.name }).className).toContain("garmentPhoto");
  });

  it("applies a saved crop instead of showing the full photo", () => {
    render(
      <GarmentFrame
        crop={{ x: 0.25, y: 0.1, width: 0.5, height: 0.8, rotation: 0 }}
        imageUrl="https://example.com/coat.jpg"
        name="Camel coat"
      />,
    );

    expect(screen.getByRole("img", { name: "Camel coat" }).closest("[data-saved-crop]")).toBeTruthy();
  });
});
