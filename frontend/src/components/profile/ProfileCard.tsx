import type { ReactNode } from "react";

import styles from "./ProfileCard.module.css";

interface ProfileCardProps {
  children: ReactNode;
  title: string;
  eyebrow?: string;
  action?: ReactNode;
}

export function ProfileCard({ action, children, eyebrow, title }: ProfileCardProps) {
  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <div>
          {eyebrow ? <span className={styles.eyebrow}>{eyebrow}</span> : null}
          <h2>{title}</h2>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
