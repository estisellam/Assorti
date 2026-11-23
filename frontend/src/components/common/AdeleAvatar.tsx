import styles from "./AdeleAvatar.module.css";

interface AdeleAvatarProps {
  className?: string;
  size?: number;
}

export function AdeleAvatar({ className, size = 44 }: AdeleAvatarProps) {
  return (
    <img
      alt=""
      className={[styles.avatar, className].filter(Boolean).join(" ")}
      height={size}
      src="/brand/adele-avatar.jpg"
      width={size}
    />
  );
}
