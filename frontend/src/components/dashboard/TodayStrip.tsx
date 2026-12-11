import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { routes } from "../../routes/paths";
import { CalendarEntryService, type CalendarEntry } from "../../services/calendarEntryService";
import { getWeather, type Weather } from "../../services/weatherService";
import styles from "./TodayStrip.module.css";

export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function TodayStrip() {
  const { t } = useTranslation();
  const [entry, setEntry] = useState<CalendarEntry | null>(null);
  const [weather, setWeather] = useState<Weather | null>(null);

  useEffect(() => {
    let isMounted = true;
    const today = new Date();

    // Each lookup fails quietly: this strip is optional and must never break the home screen.
    CalendarEntryService.list(today.getFullYear(), today.getMonth() + 1)
      .then((list) => {
        if (isMounted) {
          setEntry(list.items.find((item) => item.date === toIsoDate(today)) ?? null);
        }
      })
      .catch(() => undefined);

    getWeather()
      .then((result) => {
        if (isMounted) {
          setWeather(result.available ? result : null);
        }
      })
      .catch(() => undefined);

    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <div aria-label={t("home.todayStrip")} className={styles.strip}>
      <div className={styles.block}>
        <p className={styles.label}>{t("home.planned")}</p>
        {entry ? (
          <Link className={styles.value} to={routes.calendar}>
            {entry.outfit_name}
          </Link>
        ) : (
          <Link className={styles.muted} to={routes.calendar}>
            {t("home.nothingPlanned")}
          </Link>
        )}
      </div>
      {weather && weather.temperature_c !== null && weather.condition ? (
        <div className={styles.block}>
          <p className={styles.label}>{weather.city}</p>
          <p className={styles.value}>
            {t("home.temperature", { value: Math.round(weather.temperature_c) })} ·{" "}
            {t(`weather.${weather.condition}`)}
          </p>
        </div>
      ) : null}
    </div>
  );
}
