import type { ReactNode } from "react";

import styles from "./ProfileCard.module.css";

interface ProfileCardProps {
  children: ReactNode;
  title: string;
  description?: string;
}

export function ProfileCard({ children, title, description }: ProfileCardProps) {
  return (
    <section className={styles.section}>
      <div className={styles.intro}>
        <h2>{title}</h2>
        {description ? <p>{description}</p> : null}
      </div>
      <div className={styles.content}>{children}</div>
    </section>
  );
}
