import { Image } from "lucide-react";

import type { ImageCropRect } from "../../utils/garmentCrop";
import { CroppedGarmentImage } from "./CroppedGarmentImage";
import styles from "./GarmentFrame.module.css";

interface GarmentFrameProps {
  imageUrl: string | null;
  name: string;
  thumb?: boolean;
  className?: string;
  crop?: ImageCropRect | null;
}

export function GarmentFrame({ imageUrl, name, thumb = false, className, crop }: GarmentFrameProps) {
  return (
    <div className={[styles.frame, thumb ? styles.thumb : "", className].filter(Boolean).join(" ")}>
      {imageUrl ? (
        <CroppedGarmentImage
          alt={name}
          className={`${styles.image} garmentPhoto`}
          crop={crop}
          src={imageUrl}
        />
      ) : (
        <Image aria-hidden="true" className={styles.fallback} size={thumb ? 16 : 28} />
      )}
    </div>
  );
}
