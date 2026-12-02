import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useSearchParams } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { HomeEntry } from "./HomeEntry";

vi.mock("../services/clothingItemService", () => ({
  getClothingItems: vi.fn(),
}));

vi.mock("./DashboardPage", () => ({
  DashboardPage: () => <h1>Good morning</h1>,
}));

import { getClothingItems } from "../services/clothingItemService";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function WardrobeLanding() {
  const [params] = useSearchParams();
  return <h1>{params.get("batch") === "1" ? "Wardrobe batch" : "Wardrobe"}</h1>;
}

function renderHome(): void {
  render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/" element={<HomeEntry />} />
        <Route path="/wardrobe/new" element={<h1>Single upload</h1>} />
        <Route path="/wardrobe" element={<WardrobeLanding />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("HomeEntry", () => {
  it("shows onboarding when the wardrobe is empty", async () => {
    vi.mocked(getClothingItems).mockResolvedValue({ items: [], total: 0 });

    renderHome();

    expect(await screen.findByRole("heading", { name: "Add your first piece" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Good morning" })).toBeNull();
    expect(screen.getByText(/plain surface/)).toBeTruthy();
    expect(screen.getByText("Your photos stay on your account.")).toBeTruthy();
  });

  it("opens batch upload from onboarding", async () => {
    vi.mocked(getClothingItems).mockResolvedValue({ items: [], total: 0 });

    renderHome();

    await screen.findByRole("heading", { name: "Add your first piece" });
    fireEvent.click(screen.getByRole("button", { name: "Add several items" }));
    expect(await screen.findByRole("heading", { name: "Wardrobe batch" })).toBeTruthy();
  });

  it("opens the single-photo form from onboarding", async () => {
    vi.mocked(getClothingItems).mockResolvedValue({ items: [], total: 0 });

    renderHome();

    await screen.findByRole("heading", { name: "Add your first piece" });
    fireEvent.click(screen.getByRole("button", { name: "Upload one photo" }));
    expect(await screen.findByRole("heading", { name: "Single upload" })).toBeTruthy();
  });

  it("shows the usual home screen once the wardrobe has a garment", async () => {
    vi.mocked(getClothingItems).mockResolvedValue({ items: [], total: 1 });

    renderHome();

    expect(await screen.findByRole("heading", { name: "Good morning" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Add your first piece" })).toBeNull();
  });

  it("shows the usual home screen when the wardrobe count cannot be loaded", async () => {
    vi.mocked(getClothingItems).mockRejectedValue(new Error("offline"));

    renderHome();

    expect(await screen.findByRole("heading", { name: "Good morning" })).toBeTruthy();
  });
});
