import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../components/common/Button";
import {
  CalendarEntryService,
  type CalendarEntry,
} from "../services/calendarEntryService";
import { getApiErrorMessage } from "../services/http";
import { OutfitService } from "../services/outfitService";
import type { Outfit } from "../types/outfit";
import { resolveMediaUrl } from "../utils/imageUrl";
import styles from "./CalendarPage.module.css";

function isoDate(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function monthCells(cursor: Date): Date[] {
  const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
  const start = new Date(first);
  start.setDate(1 - first.getDay());
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(start);
    day.setDate(start.getDate() + index);
    return day;
  });
}

export function CalendarPage() {
  const { t, i18n } = useTranslation();
  const [cursor, setCursor] = useState(() => new Date());
  const [entries, setEntries] = useState<CalendarEntry[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [outfitId, setOutfitId] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const locale = i18n.language === "he" ? "he" : "en";
  const monthFormat = useMemo(
    () => new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }),
    [locale],
  );
  const dayFormat = useMemo(
    () => new Intl.DateTimeFormat(locale, { day: "numeric", month: "long", year: "numeric" }),
    [locale],
  );
  const weekdayFormat = useMemo(
    () => new Intl.DateTimeFormat(locale, { weekday: "short" }),
    [locale],
  );
  const weekdays = useMemo(() => {
    const sunday = new Date(2026, 0, 4);
    return Array.from({ length: 7 }, (_, index) => {
      const day = new Date(sunday);
      day.setDate(sunday.getDate() + index);
      return weekdayFormat.format(day);
    });
  }, [weekdayFormat]);
  const cells = useMemo(() => monthCells(cursor), [cursor]);
  const byDate = useMemo(
    () => new Map(entries.map((entry) => [entry.date, entry])),
    [entries],
  );
  const selectedEntry = selectedDate ? byDate.get(selectedDate) ?? null : null;
  const today = isoDate(new Date());

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setError(null);
    Promise.all([
      CalendarEntryService.list(cursor.getFullYear(), cursor.getMonth() + 1),
      OutfitService.list(),
    ])
      .then(([entryPage, outfitPage]) => {
        if (cancelled) {
          return;
        }
        setEntries(entryPage.items);
        setOutfits(outfitPage.items);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(getApiErrorMessage(cause));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [cursor, t]);

  function shiftMonth(amount: number) {
    setCursor((current) => new Date(current.getFullYear(), current.getMonth() + amount, 1));
    setSelectedDate(null);
  }

  function selectDay(date: string) {
    setSelectedDate(date);
    setOutfitId(byDate.get(date)?.outfit_id ?? outfits[0]?.id ?? "");
    setError(null);
  }

  async function saveDay() {
    if (!selectedDate || !outfitId) {
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const saved = await CalendarEntryService.assign(selectedDate, outfitId);
      setEntries((current) => [
        ...current.filter((entry) => entry.date !== saved.date),
        saved,
      ]);
    } catch (cause: unknown) {
      setError(getApiErrorMessage(cause));
    } finally {
      setIsSaving(false);
    }
  }

  async function clearDay() {
    if (!selectedDate) {
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      await CalendarEntryService.clear(selectedDate);
      setEntries((current) => current.filter((entry) => entry.date !== selectedDate));
      setOutfitId(outfits[0]?.id ?? "");
    } catch (cause: unknown) {
      setError(getApiErrorMessage(cause));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>{t("calendar.title")}</h1>
        <div className={styles.monthNav}>
          <button className={styles.navButton} onClick={() => shiftMonth(-1)} type="button">
            {t("calendar.previous")}
          </button>
          <h2 className={styles.month}>{monthFormat.format(cursor)}</h2>
          <button className={styles.navButton} onClick={() => shiftMonth(1)} type="button">
            {t("calendar.next")}
          </button>
        </div>
      </header>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      {isLoading ? <p className={styles.status}>{t("calendar.loading")}</p> : null}

      <div className={styles.weekdays} aria-hidden="true">
        {weekdays.map((label) => (
          <span className={styles.weekday} key={label}>
            {label}
          </span>
        ))}
      </div>

      <div className={styles.grid} role="grid" aria-label={t("calendar.title")}>
        {cells.map((day) => {
          const date = isoDate(day);
          const entry = byDate.get(date);
          const inMonth = day.getMonth() === cursor.getMonth();
          const thumbnail = entry ? resolveMediaUrl(entry.thumbnail_path) : null;
          const label = entry
            ? t("calendar.dayWithOutfit", {
                date: dayFormat.format(day),
                outfit: entry.outfit_name,
              })
            : t("calendar.day", { date: dayFormat.format(day) });
          return (
            <button
              aria-pressed={selectedDate === date}
              aria-label={label}
              className={[
                styles.day,
                inMonth ? "" : styles.dayOutside,
                selectedDate === date ? styles.daySelected : "",
                date === today ? styles.dayToday : "",
              ]
                .filter(Boolean)
                .join(" ")}
              key={date}
              onClick={() => selectDay(date)}
              type="button"
            >
              <span>{day.getDate()}</span>
              {thumbnail ? (
                <img alt="" className={styles.thumb} src={thumbnail} />
              ) : entry ? (
                <span className={styles.outfitName}>{entry.outfit_name}</span>
              ) : null}
            </button>
          );
        })}
      </div>

      {selectedDate ? (
        <section aria-label={t("calendar.assign")} className={styles.panel}>
          <h2 className={styles.panelTitle}>
            {dayFormat.format(new Date(`${selectedDate}T00:00:00`))}
          </h2>
          {outfits.length === 0 ? (
            <p className={styles.status}>{t("calendar.noOutfits")}</p>
          ) : (
            <label className={styles.field}>
              {t("calendar.outfit")}
              <select
                onChange={(event) => setOutfitId(event.target.value)}
                value={outfitId}
              >
                {outfits.map((outfit) => (
                  <option key={outfit.id} value={outfit.id}>
                    {outfit.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className={styles.actions}>
            <Button disabled={isSaving || outfits.length === 0} onClick={() => void saveDay()} type="button">
              {t("common.save")}
            </Button>
            {selectedEntry ? (
              <Button
                disabled={isSaving}
                onClick={() => void clearDay()}
                type="button"
                variant="secondary"
              >
                {t("calendar.clearDay")}
              </Button>
            ) : null}
          </div>
        </section>
      ) : null}
    </div>
  );
}
