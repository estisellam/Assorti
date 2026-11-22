import type { HTMLAttributes, ReactNode } from "react";

import styles from "./Badge.module.css";

type BadgeTone = "neutral" | "accent" | "success" | "warning" | "error";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  children: ReactNode;
  tone?: BadgeTone;
  icon?: ReactNode;
}

export function Badge({ children, tone = "neutral", icon, className, ...props }: BadgeProps) {
  const classes = [styles.badge, styles[tone], className ?? ""].filter(Boolean).join(" ");

  return (
    <span className={classes} {...props}>
      {icon}
      {children}
    </span>
  );
}
