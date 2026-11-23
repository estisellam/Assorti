import { CalendarDays } from "lucide-react";

import styles from "./CalendarPage.module.css";

export function CalendarPage() {
  return (
    <div className={styles.page}>
      <header>
        <span className={styles.eyebrow}>le calendrier</span>
        <h1 className={styles.title}>Calendar</h1>
      </header>

      <section aria-labelledby="calendar-coming-soon" className={styles.placeholder}>
        <CalendarDays aria-hidden="true" size={38} />
        <h2 id="calendar-coming-soon">Plan your looks, coming soon</h2>
        <p>
          Soon you&apos;ll be able to plan looks for upcoming days and events, and look back on
          what you wore. This page is a placeholder while the feature is being built.
        </p>
      </section>
    </div>
  );
}
