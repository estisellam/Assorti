import i18n from "../../i18n";
import { translateLabel } from "../../i18n/labels";
import { formatOccasionLabel } from "../../utils/format";

const GENERIC_REASONS = new Set([
  "chosen from your wardrobe for this occasion",
  "chosen from your wardrobe",
]);

interface LookSource {
  description: string | null;
  occasion: string | null;
  clothing_items: Array<{ name: string }>;
}

/** Prefer Adèle's generated reason. The old generic line is replaced with a specific sentence. */
export function lookNote(outfit: LookSource): string {
  const description = outfit.description?.trim() ?? "";
  const normalized = description.replace(/\.+$/, "").trim().toLowerCase();
  if (description && !GENERIC_REASONS.has(normalized)) {
    return description;
  }
  return specificLookReason(outfit);
}

export function specificLookReason(outfit: LookSource): string {
  if (i18n.language.toLowerCase().startsWith("he")) {
    return hebrewLookReason(outfit);
  }
  const names = outfit.clothing_items.map((item) => item.name.trim()).filter(Boolean);
  const pieces = piecePhrase(names);
  const occasion = formatOccasionLabel(outfit.occasion);
  const verb = pieces === "These pieces" || / and |,/.test(pieces) ? "work" : "works";
  const because = "because they share one level of formality and the colours sit in the same register.";
  if (occasion) {
    return `${pieces} ${verb} for ${occasion} ${because}`;
  }
  return `${pieces} ${verb} together ${because}`;
}

function hebrewLookReason(outfit: LookSource): string {
  const names = outfit.clothing_items.map((item) => item.name.trim()).filter(Boolean);
  const occasion = formatOccasionLabel(outfit.occasion);
  const occasionLabel = occasion ? translateLabel(occasion) : "";
  const because = "כי הם באותה רמת רשמיות והצבעים באותו גוון.";
  const pieces =
    names.length === 0
      ? "הפריטים האלה"
      : names.length === 1
        ? names[0]
        : names.length === 2
          ? `${names[0]} ו${names[1]}`
          : `${names.slice(0, -1).join(", ")} ו${names[names.length - 1]}`;
  if (occasionLabel) {
    return `${pieces} מתאימים ל${occasionLabel} ${because}`;
  }
  return `${pieces} מתאימים יחד ${because}`;
}

function piecePhrase(names: string[]): string {
  if (names.length === 0) {
    return "These pieces";
  }
  if (names.length === 1) {
    return `The ${names[0]}`;
  }
  if (names.length === 2) {
    return `The ${names[0]} and ${names[1]}`;
  }
  return `The ${names.slice(0, -1).join(", ")}, and ${names[names.length - 1]}`;
}
