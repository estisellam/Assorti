import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CalendarPage } from "./CalendarPage";
import { CalendarEntryService } from "../services/calendarEntryService";
import { OutfitService } from "../services/outfitService";
import type { Outfit } from "../types/outfit";

vi.mock("../services/calendarEntryService", () => ({
  CalendarEntryService: {
    list: vi.fn(),
    assign: vi.fn(),
    clear: vi.fn(),
  },
}));

vi.mock("../services/outfitService", () => ({
  OutfitService: { list: vi.fn() },
}));

afterEach(cleanup);

function isoDate(value: Date): string {
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${value.getFullYear()}-${month}-${day}`;
}

const outfit = {
  id: "outfit-1",
  name: "Linen day",
  clothing_items: [],
} as unknown as Outfit;

describe("CalendarPage", () => {
  it("shows an assigned outfit and saves a different day", async () => {
    const today = new Date();
    const date = isoDate(today);
    vi.mocked(CalendarEntryService.list).mockResolvedValue({
      items: [
        {
          id: "entry-1",
          date,
          outfit_id: "outfit-1",
          outfit_name: "Linen day",
          thumbnail_path: null,
        },
      ],
      total: 1,
    });
    vi.mocked(OutfitService.list).mockResolvedValue({ items: [outfit], total: 1 });
    vi.mocked(CalendarEntryService.assign).mockResolvedValue({
      id: "entry-1",
      date,
      outfit_id: "outfit-1",
      outfit_name: "Linen day",
      thumbnail_path: null,
    });

    render(<CalendarPage />);

    const day = await screen.findByRole("button", { name: /Linen day/ });
    expect(day.textContent).toContain("Linen day");
    fireEvent.click(day);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(CalendarEntryService.assign).toHaveBeenCalledWith(date, "outfit-1"),
    );
  });

  it("shows an error when the month cannot be loaded", async () => {
    vi.mocked(CalendarEntryService.list).mockRejectedValue(new Error("calendar down"));
    vi.mocked(OutfitService.list).mockResolvedValue({ items: [], total: 0 });

    render(<CalendarPage />);

    expect(await screen.findByRole("alert")).toHaveProperty("textContent", "calendar down");
  });
});
