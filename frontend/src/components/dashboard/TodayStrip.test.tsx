import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TodayStrip, toIsoDate } from "./TodayStrip";

vi.mock("../../services/calendarEntryService", () => ({
  CalendarEntryService: { list: vi.fn() },
}));
vi.mock("../../services/weatherService", () => ({ getWeather: vi.fn() }));

import { CalendarEntryService } from "../../services/calendarEntryService";
import { getWeather } from "../../services/weatherService";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function renderStrip(): void {
  render(
    <MemoryRouter>
      <TodayStrip />
    </MemoryRouter>,
  );
}

describe("TodayStrip", () => {
  it("shows today's planned outfit and the weather", async () => {
    vi.mocked(CalendarEntryService.list).mockResolvedValue({
      total: 1,
      items: [
        { id: "1", date: toIsoDate(new Date()), outfit_id: "o", outfit_name: "Linen day", thumbnail_path: null },
      ],
    });
    vi.mocked(getWeather).mockResolvedValue({
      available: true,
      city: "Lyon",
      temperature_c: 12.4,
      condition: "rain",
    });
    renderStrip();
    expect(await screen.findByText("Linen day")).toBeTruthy();
    expect(await screen.findByText("Lyon")).toBeTruthy();
  });

  it("stays quiet when both lookups fail", async () => {
    vi.mocked(CalendarEntryService.list).mockRejectedValue(new Error("down"));
    vi.mocked(getWeather).mockRejectedValue(new Error("down"));
    renderStrip();
    await waitFor(() => expect(getWeather).toHaveBeenCalled());
    expect(screen.queryByText("Lyon")).toBeNull();
  });
});
