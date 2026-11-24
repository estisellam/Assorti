import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { GarmentPhotoCropper } from "./GarmentPhotoCropper";

afterEach(cleanup);

beforeAll(() => {
  class FakeResizeObserver {
    private readonly callback: ResizeObserverCallback;

    constructor(callback: ResizeObserverCallback) {
      this.callback = callback;
    }

    observe(target: Element): void {
      this.callback(
        [{ target, contentRect: { width: 300, height: 400 } } as ResizeObserverEntry],
        this as unknown as ResizeObserver,
      );
    }

    unobserve(): void {}
    disconnect(): void {}
  }

  // jsdom has no ResizeObserver; the cropper only needs the one measurement.
  (globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
    FakeResizeObserver as unknown as typeof ResizeObserver;
});

function loadImage(naturalWidth: number, naturalHeight: number): void {
  const img = screen.getByAltText("") as HTMLImageElement;
  Object.defineProperty(img, "naturalWidth", { value: naturalWidth, configurable: true });
  Object.defineProperty(img, "naturalHeight", { value: naturalHeight, configurable: true });
  fireEvent.load(img);
}

describe("GarmentPhotoCropper", () => {
  it("saves a full-cover crop by default once the image loads", () => {
    const onSave = vi.fn();
    render(<GarmentPhotoCropper imageUrl="https://example.test/garment.jpg" onCancel={vi.fn()} onSave={onSave} />);

    loadImage(900, 1200); // 3:4, matches the 300x400 viewport exactly.
    fireEvent.click(screen.getByRole("button", { name: "Save photo" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    const crop = onSave.mock.calls[0][0];
    expect(crop.rotation).toBe(0);
    expect(crop.x).toBeCloseTo(0, 2);
    expect(crop.y).toBeCloseTo(0, 2);
    expect(crop.width).toBeCloseTo(1, 2);
    expect(crop.height).toBeCloseTo(1, 2);
  });

  it("zooming in before saving shrinks the saved crop rectangle", () => {
    const onSave = vi.fn();
    render(<GarmentPhotoCropper imageUrl="https://example.test/garment.jpg" onCancel={vi.fn()} onSave={onSave} />);

    loadImage(900, 1200);
    fireEvent.change(screen.getByLabelText("Zoom"), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Save photo" }));

    const crop = onSave.mock.calls[0][0];
    expect(crop.width).toBeCloseTo(0.5, 2);
    expect(crop.height).toBeCloseTo(0.5, 2);
  });

  it("rotating resets the pan and is reflected in the saved crop", () => {
    const onSave = vi.fn();
    render(<GarmentPhotoCropper imageUrl="https://example.test/garment.jpg" onCancel={vi.fn()} onSave={onSave} />);

    loadImage(900, 1200);
    fireEvent.click(screen.getByRole("button", { name: "Rotate 90°" }));
    fireEvent.click(screen.getByRole("button", { name: "Save photo" }));

    expect(onSave.mock.calls[0][0].rotation).toBe(90);
  });

  it("cancel does not save a crop", () => {
    const onSave = vi.fn();
    const onCancel = vi.fn();
    render(<GarmentPhotoCropper imageUrl="https://example.test/garment.jpg" onCancel={onCancel} onSave={onSave} />);

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onSave).not.toHaveBeenCalled();
  });
});
