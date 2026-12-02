import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  baseCoverScale,
  cropFromTransform,
  defaultTransform,
  nextRotation,
  rotatedDimensions,
  transformFromCrop,
  type CropTransform,
  type ImageCropRect,
} from "../../utils/garmentCrop";
import styles from "./GarmentAnalysisDialog.module.css";

const PAN_STEP = 12;

interface GarmentPhotoCropperProps {
  imageUrl: string;
  initialCrop?: ImageCropRect | null;
  onSave: (crop: ImageCropRect) => void;
  onCancel: () => void;
}

export function GarmentPhotoCropper({ imageUrl, initialCrop, onSave, onCancel }: GarmentPhotoCropperProps) {
  const { t } = useTranslation();
  const frameRef = useRef<HTMLDivElement | null>(null);
  const [natural, setNatural] = useState<{ width: number; height: number } | null>(null);
  const [viewport, setViewport] = useState<{ width: number; height: number } | null>(null);
  const [transform, setTransform] = useState<CropTransform>(defaultTransform());
  const dragRef = useRef<{ startX: number; startY: number; panX: number; panY: number } | null>(null);

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return undefined;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width > 0 && height > 0) setViewport({ width, height });
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!natural || !viewport) return;
    setTransform(
      initialCrop ? transformFromCrop(natural, viewport, initialCrop) : defaultTransform(),
    );
    // Only recompute the starting transform when the image/viewport first become known.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [natural, viewport]);

  const rotated = natural ? rotatedDimensions(natural, transform.rotation) : null;
  const scale = natural && viewport && rotated ? baseCoverScale(viewport, rotated) * transform.zoom : 1;

  function onPointerDown(event: React.PointerEvent<HTMLDivElement>): void {
    event.currentTarget.setPointerCapture(event.pointerId);
    dragRef.current = { startX: event.clientX, startY: event.clientY, panX: transform.panX, panY: transform.panY };
  }

  function onPointerMove(event: React.PointerEvent<HTMLDivElement>): void {
    const drag = dragRef.current;
    if (!drag) return;
    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    setTransform((current) => ({ ...current, panX: drag.panX + dx, panY: drag.panY + dy }));
  }

  function onPointerUp(event: React.PointerEvent<HTMLDivElement>): void {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    dragRef.current = null;
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>): void {
    const deltas: Record<string, [number, number]> = {
      ArrowLeft: [PAN_STEP, 0],
      ArrowRight: [-PAN_STEP, 0],
      ArrowUp: [0, PAN_STEP],
      ArrowDown: [0, -PAN_STEP],
    };
    const delta = deltas[event.key];
    if (!delta) return;
    event.preventDefault();
    setTransform((current) => ({ ...current, panX: current.panX + delta[0], panY: current.panY + delta[1] }));
  }

  function rotate(): void {
    setTransform((current) => ({ ...current, rotation: nextRotation(current.rotation), panX: 0, panY: 0 }));
  }

  function reset(): void {
    setTransform(defaultTransform());
  }

  function save(): void {
    if (!natural || !viewport) return;
    onSave(cropFromTransform(natural, viewport, transform));
  }

  return (
    <div className={styles.cropOverlay} role="presentation">
      <section aria-labelledby="crop-title" aria-modal="true" className={styles.cropDialog} role="dialog">
        <h3 id="crop-title">{t("analysis.adjust")}</h3>
        <div
          aria-label={t("analysis.drag")}
          className={styles.cropFrame}
          onKeyDown={onKeyDown}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          ref={frameRef}
          role="group"
          tabIndex={0}
        >
          <img
            alt=""
            onLoad={(event) => {
              const target = event.currentTarget;
              setNatural({ width: target.naturalWidth, height: target.naturalHeight });
            }}
            src={imageUrl}
            style={{
              transform: `translate(${transform.panX}px, ${transform.panY}px) rotate(${transform.rotation}deg) scale(${scale})`,
            }}
          />
        </div>
        <div className={styles.cropControls}>
          <div className={styles.cropRow}>
            <label htmlFor="crop-zoom">{t("analysis.zoom")}</label>
            <input
              id="crop-zoom"
              max={4}
              min={1}
              onChange={(event) => setTransform((current) => ({ ...current, zoom: Number(event.target.value) }))}
              step={0.05}
              type="range"
              value={transform.zoom}
            />
          </div>
          <div className={styles.cropActions}>
            <button className={styles.secondary} onClick={rotate} type="button">{t("analysis.rotate")}</button>
            <button className={styles.secondary} onClick={reset} type="button">{t("common.reset")}</button>
          </div>
          <div className={styles.cropActions}>
            <button className={styles.secondary} onClick={onCancel} type="button">{t("common.cancel")}</button>
            <button className={styles.primary} onClick={save} type="button">{t("analysis.savePhoto")}</button>
          </div>
        </div>
      </section>
    </div>
  );
}
