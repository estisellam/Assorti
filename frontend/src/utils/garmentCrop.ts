/**
 * Pure geometry for the non-destructive garment photo crop tool.
 *
 * The crop tool renders the original image with a CSS transform
 * (`translate(pan) rotate(rotation) scale(scale)`, pan applied outermost so
 * it stays in constant viewport pixels regardless of zoom/rotation) inside a
 * fixed-size viewport. These helpers convert between that live transform
 * state and the saved crop rectangle (x/y/width/height fractions of the
 * *rotated* image, 0-1, plus the rotation itself) that the backend stores.
 */

export type Rotation = 0 | 90 | 180 | 270;

export interface ImageCropRect {
  x: number;
  y: number;
  width: number;
  height: number;
  rotation: Rotation;
}

export interface CropTransform {
  panX: number;
  panY: number;
  zoom: number;
  rotation: Rotation;
}

interface Size {
  width: number;
  height: number;
}

export function rotatedDimensions(natural: Size, rotation: Rotation): Size {
  return rotation === 90 || rotation === 270
    ? { width: natural.height, height: natural.width }
    : { width: natural.width, height: natural.height };
}

/** Scale that makes the rotated image fully cover the viewport (object-fit: cover). */
export function baseCoverScale(viewport: Size, rotated: Size): number {
  if (rotated.width <= 0 || rotated.height <= 0) {
    return 1;
  }
  return Math.max(viewport.width / rotated.width, viewport.height / rotated.height);
}

export function nextRotation(rotation: Rotation): Rotation {
  return ((rotation + 90) % 360) as Rotation;
}

/** Derive the saved crop rectangle from the tool's current interactive transform. */
export function cropFromTransform(
  natural: Size,
  viewport: Size,
  transform: CropTransform,
): ImageCropRect {
  const rotated = rotatedDimensions(natural, transform.rotation);
  const base = baseCoverScale(viewport, rotated);
  const scale = base * transform.zoom;
  const dispW = rotated.width * scale;
  const dispH = rotated.height * scale;

  const width = clamp(viewport.width / dispW, 0.01, 1);
  const height = clamp(viewport.height / dispH, 0.01, 1);
  const x = clamp(0.5 - (viewport.width / 2 + transform.panX) / dispW, 0, 1 - width);
  const y = clamp(0.5 - (viewport.height / 2 + transform.panY) / dispH, 0, 1 - height);

  return { x, y, width, height, rotation: transform.rotation };
}

/** Derive the tool's initial transform that reproduces an already-saved crop. */
export function transformFromCrop(
  natural: Size,
  viewport: Size,
  crop: ImageCropRect,
): CropTransform {
  const rotated = rotatedDimensions(natural, crop.rotation);
  const base = baseCoverScale(viewport, rotated);
  const dispWFromWidth = viewport.width / Math.max(crop.width, 0.001);
  const scale = dispWFromWidth / rotated.width;
  const zoom = base > 0 ? scale / base : 1;
  const dispW = rotated.width * scale;
  const dispH = rotated.height * scale;
  const panX = (0.5 - crop.x) * dispW - viewport.width / 2;
  const panY = (0.5 - crop.y) * dispH - viewport.height / 2;

  return { panX, panY, zoom: clamp(zoom, 1, 8), rotation: crop.rotation };
}

export function defaultTransform(rotation: Rotation = 0): CropTransform {
  return { panX: 0, panY: 0, zoom: 1, rotation };
}

/** CSS transform that reproduces a saved crop inside a frame of `viewport` size. */
export function cropDisplayTransform(natural: Size, viewport: Size, crop: ImageCropRect): string {
  const transform = transformFromCrop(natural, viewport, crop);
  const rotated = rotatedDimensions(natural, transform.rotation);
  const scale = baseCoverScale(viewport, rotated) * transform.zoom;
  return `translate(${transform.panX}px, ${transform.panY}px) rotate(${transform.rotation}deg) scale(${scale})`;
}

export function hasVisibleCrop(crop: ImageCropRect | null | undefined): crop is ImageCropRect {
  if (!crop) {
    return false;
  }
  return (
    crop.rotation !== 0 ||
    crop.x > 0.001 ||
    crop.y > 0.001 ||
    crop.width < 0.999 ||
    crop.height < 0.999
  );
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}
