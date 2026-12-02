import { useEffect, useRef, useState } from "react";

import {
  cropDisplayTransform,
  hasVisibleCrop,
  type ImageCropRect,
} from "../../utils/garmentCrop";
import styles from "./CroppedGarmentImage.module.css";

interface CroppedGarmentImageProps {
  src: string;
  alt: string;
  crop?: ImageCropRect | null;
  className?: string;
}

export function CroppedGarmentImage({ src, alt, crop, className }: CroppedGarmentImageProps) {
  const frameRef = useRef<HTMLSpanElement>(null);
  const [natural, setNatural] = useState<{ width: number; height: number } | null>(null);
  const [viewport, setViewport] = useState<{ width: number; height: number } | null>(null);
  const cropped = hasVisibleCrop(crop);

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame || !cropped || typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width > 0 && height > 0) {
        setViewport({ width, height });
      }
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, [cropped]);

  if (!cropped) {
    return <img alt={alt} className={className} src={src} />;
  }

  const transform =
    natural && viewport ? cropDisplayTransform(natural, viewport, crop) : undefined;

  return (
    <span className={styles.viewport} data-saved-crop="" ref={frameRef}>
      <img
        alt={alt}
        className={`${styles.photo} garmentPhoto`}
        onLoad={(event) => {
          const target = event.currentTarget;
          if (target.naturalWidth > 0 && target.naturalHeight > 0) {
            setNatural({ width: target.naturalWidth, height: target.naturalHeight });
          }
        }}
        src={src}
        style={transform ? { transform } : undefined}
      />
    </span>
  );
}
