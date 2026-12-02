import i18n from "../i18n";
import { activeIntlLocale } from "../i18n/labels";

/** Sentence-case the first letter of an occasion key such as "casual" or "black_tie". */
export function formatOccasionLabel(value: string | null | undefined): string | null {
  const cleaned = (value ?? "").replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
  if (!cleaned) {
    return null;
  }
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
}

export function formatShortDate(value: string): string {
  return new Intl.DateTimeFormat(activeIntlLocale(), {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
}


export function formatMonthDay(value: string): string {
  return new Intl.DateTimeFormat(activeIntlLocale(), {
    month: "short",
    day: "numeric",
  }).format(new Date(value));
}

export function getFirstName(displayName: string): string {
  const [firstName] = displayName.trim().split(/\s+/);
  return firstName || displayName;
}

export function formatLongDate(value: Date): string {
  return new Intl.DateTimeFormat(activeIntlLocale(), {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(value);
}

export function formatTime(value: string): string {
  return new Intl.DateTimeFormat(activeIntlLocale(), {
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

export function getTimeOfDayGreeting(value: Date = new Date()): string {
  const hour = value.getHours();
  if (hour < 12) {
    return i18n.t("greeting.morning");
  }
  if (hour < 18) {
    return i18n.t("greeting.afternoon");
  }
  return i18n.t("greeting.evening");
}
