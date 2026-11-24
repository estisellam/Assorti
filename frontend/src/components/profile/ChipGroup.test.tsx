import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChipGroup } from "./ChipGroup";

afterEach(cleanup);

describe("ChipGroup", () => {
  it("toggles an option and reflects the selected state", () => {
    const onToggle = vi.fn();
    render(
      <ChipGroup
        label="Colours"
        onAddCustom={vi.fn()}
        onToggle={onToggle}
        options={["Black", "White"]}
        selected={["Black"]}
      />,
    );

    const blackChip = screen.getByRole("button", { name: /Black/ });
    expect(blackChip.getAttribute("aria-pressed")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: /White/ }));
    expect(onToggle).toHaveBeenCalledWith("White");
  });

  it("reveals an inline input for 'add your own' and submits a trimmed custom value", () => {
    const onAddCustom = vi.fn();
    render(
      <ChipGroup
        label="Colours"
        onAddCustom={onAddCustom}
        onToggle={vi.fn()}
        options={["Black"]}
        selected={[]}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "+ Add your own" }));
    const input = screen.getByLabelText("Add your own colours");
    fireEvent.change(input, { target: { value: "  Sage green  " } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));

    expect(onAddCustom).toHaveBeenCalledWith("Sage green");
  });

  it("shows an already-selected custom value as its own chip", () => {
    render(
      <ChipGroup
        label="Colours"
        onAddCustom={vi.fn()}
        onToggle={vi.fn()}
        options={["Black"]}
        selected={["Black", "Sage green"]}
      />,
    );

    const customChip = screen.getByRole("button", { name: /Sage green/ });
    expect(customChip.getAttribute("aria-pressed")).toBe("true");
  });
});
