import { Image } from "lucide-react";

import styles from "./GarmentFrame.module.css";

interface GarmentFrameProps {
  imageUrl: string | null;
  name: string;
  thumb?: boolean;
  className?: string;
}

export function GarmentFrame({ imageUrl, name, thumb = false, className }: GarmentFrameProps) {
  return (
    <div className={[styles.frame, thumb ? styles.thumb : "", className].filter(Boolean).join(" ")}>
      {imageUrl ? (
        <img alt={name} className={`${styles.image} garmentPhoto`} src={imageUrl} />
      ) : (
        <Image aria-hidden="true" className={styles.fallback} size={thumb ? 16 : 28} />
      )}
    </div>
  );
}
