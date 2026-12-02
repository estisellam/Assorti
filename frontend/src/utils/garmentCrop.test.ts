import { describe, expect, it } from "vitest";

import {
  cropDisplayTransform,
  cropFromTransform,
  defaultTransform,
  nextRotation,
  transformFromCrop,
} from "./garmentCrop";

const NATURAL = { width: 1200, height: 1600 }; // 3:4 portrait
const VIEWPORT = { width: 300, height: 400 }; // 3:4 frame

describe("cropFromTransform", () => {
  it("saves a full-cover crop (centered, zoom 1) as roughly the whole image", () => {
    const crop = cropFromTransform(NATURAL, VIEWPORT, defaultTransform());

    expect(crop.x).toBeCloseTo(0, 5);
    expect(crop.y).toBeCloseTo(0, 5);
    expect(crop.width).toBeCloseTo(1, 5);
    expect(crop.height).toBeCloseTo(1, 5);
    expect(crop.rotation).toBe(0);
  });

  it("zooming in shrinks the saved crop rectangle and keeps it centered", () => {
    const crop = cropFromTransform(NATURAL, VIEWPORT, { panX: 0, panY: 0, zoom: 2, rotation: 0 });

    expect(crop.width).toBeCloseTo(0.5, 5);
    expect(crop.height).toBeCloseTo(0.5, 5);
    expect(crop.x).toBeCloseTo(0.25, 5);
    expect(crop.y).toBeCloseTo(0.25, 5);
  });

  it("panning shifts the crop rectangle without changing its size", () => {
    const centered = cropFromTransform(NATURAL, VIEWPORT, { panX: 0, panY: 0, zoom: 2, rotation: 0 });
    const panned = cropFromTransform(NATURAL, VIEWPORT, { panX: -50, panY: 0, zoom: 2, rotation: 0 });

    expect(panned.width).toBeCloseTo(centered.width, 5);
    expect(panned.x).toBeGreaterThan(centered.x);
  });

  it("never produces a rectangle that exceeds the image bounds", () => {
    const crop = cropFromTransform(NATURAL, VIEWPORT, { panX: 10000, panY: 10000, zoom: 3, rotation: 0 });

    expect(crop.x + crop.width).toBeLessThanOrEqual(1 + 1e-6);
    expect(crop.y + crop.height).toBeLessThanOrEqual(1 + 1e-6);
    expect(crop.x).toBeGreaterThanOrEqual(0);
    expect(crop.y).toBeGreaterThanOrEqual(0);
  });

  it("carries the rotation through unchanged", () => {
    const crop = cropFromTransform(NATURAL, VIEWPORT, defaultTransform(90));
    expect(crop.rotation).toBe(90);
  });
});

describe("transformFromCrop", () => {
  it("round-trips a saved crop back to an equivalent transform", () => {
    const original = { panX: -40, panY: 15, zoom: 1.8, rotation: 0 as const };
    const saved = cropFromTransform(NATURAL, VIEWPORT, original);
    const restored = transformFromCrop(NATURAL, VIEWPORT, saved);

    expect(restored.zoom).toBeCloseTo(original.zoom, 3);
    expect(restored.panX).toBeCloseTo(original.panX, 1);
    expect(restored.panY).toBeCloseTo(original.panY, 1);
    expect(restored.rotation).toBe(0);
  });

  it("round-trips through a 90-degree rotation", () => {
    const original = { panX: 20, panY: -10, zoom: 1.4, rotation: 90 as const };
    const saved = cropFromTransform(NATURAL, VIEWPORT, original);
    const restored = transformFromCrop(NATURAL, VIEWPORT, saved);

    expect(restored.zoom).toBeCloseTo(original.zoom, 3);
    expect(restored.panX).toBeCloseTo(original.panX, 1);
    expect(restored.panY).toBeCloseTo(original.panY, 1);
    expect(restored.rotation).toBe(90);
  });
});

describe("cropDisplayTransform", () => {
  it("shifts the photo so a saved right-side crop fills the frame", () => {
    const crop = { x: 0.5, y: 0, width: 0.5, height: 1, rotation: 0 as const };
    const transform = transformFromCrop(NATURAL, VIEWPORT, crop);

    expect(transform.panX).toBeLessThan(0);
    expect(cropDisplayTransform(NATURAL, VIEWPORT, crop)).toContain(
      `translate(${transform.panX}px, ${transform.panY}px) rotate(0deg)`,
    );
  });
});

describe("nextRotation", () => {
  it("cycles clockwise through the four quarter turns", () => {
    expect(nextRotation(0)).toBe(90);
    expect(nextRotation(90)).toBe(180);
    expect(nextRotation(180)).toBe(270);
    expect(nextRotation(270)).toBe(0);
  });
});
