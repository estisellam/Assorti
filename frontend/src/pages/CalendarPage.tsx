import { CalendarDays } from "lucide-react";
import { useTranslation } from "react-i18next";

import styles from "./CalendarPage.module.css";

export function CalendarPage() {
  const { t } = useTranslation();

  return (
    <div className={styles.page}>
      <header>
        <h1 className={styles.title}>{t("calendar.title")}</h1>
      </header>

      <section aria-labelledby="calendar-coming-soon" className={styles.placeholder}>
        <CalendarDays aria-hidden="true" size={38} />
        <h2 id="calendar-coming-soon">{t("calendar.soonTitle")}</h2>
        <p>{t("calendar.soonBody")}</p>
      </section>
    </div>
  );
}
