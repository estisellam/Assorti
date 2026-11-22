import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RightRail } from "./RightRail";

afterEach(cleanup);

const baseFilters = {
  season: "",
  occasion: "",
  favoritesOnly: false,
  color: "",
};

describe("RightRail", () => {
  it("reports a season selection through the shared Select", () => {
    const onChange = vi.fn();
    render(
      <MemoryRouter>
        <RightRail filters={baseFilters} onChange={onChange} onClear={vi.fn()} />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Season"), {
      target: { value: "Summer" },
    });

    expect(onChange).toHaveBeenCalledWith({ ...baseFilters, season: "Summer" });
  });

  it("disables Clear until a filter is active", () => {
    const { rerender } = render(
      <MemoryRouter>
        <RightRail filters={baseFilters} onChange={vi.fn()} onClear={vi.fn()} />
      </MemoryRouter>,
    );

    expect(
      (screen.getByLabelText("Clear dashboard filters") as HTMLButtonElement).disabled,
    ).toBe(true);

    rerender(
      <MemoryRouter>
        <RightRail
          filters={{ ...baseFilters, occasion: "Work" }}
          onChange={vi.fn()}
          onClear={vi.fn()}
        />
      </MemoryRouter>,
    );

    expect(
      (screen.getByLabelText("Clear dashboard filters") as HTMLButtonElement).disabled,
    ).toBe(false);
  });
});
