import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BatchUploadDialog } from "./BatchUploadDialog";

afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe("BatchUploadDialog", () => {
  it("explains the photo setup and can hide those tips", () => {
    render(
      <BatchUploadDialog
        categories={[]}
        isOpen
        onClose={vi.fn()}
        onFallback={vi.fn()}
        onSaved={vi.fn()}
      />,
    );

    expect(screen.getByText(/plain surface/)).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", { name: "Don't show again" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    expect(screen.getByText("Choose photo")).toBeTruthy();
    expect(localStorage.getItem("assortie-batch-tips-hidden")).toBe("1");
  });
});
