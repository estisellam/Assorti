import type { StylistMessage } from "../../types/stylist";

export const VACATION_PHOTO_SRC = "/brand/adele-vacation.jpg";

const CONTACT_HREF = "/accessibility#a11y-contact";

export interface VacationNotice {
  locale: "he" | "en";
  photoAlt: string;
  note: string;
  link: { href: string; label: string };
  /** Short presence line for the chat header. */
  presence: string;
}

export function vacationLocale(text: string): "he" | "en" {
  return /[\u0590-\u05FF]/.test(text) ? "he" : "en";
}

export function buildVacationNotice(userMessage: string): VacationNotice {
  if (vacationLocale(userMessage) === "he") {
    return {
      locale: "he",
      photoAlt: "אדל בחופשה על החוף",
      note: "יצאתי לחופשה. אם צריך משהו לפני שאחזור, אפשר ליצור קשר עם המעסיק שלי.",
      link: { href: CONTACT_HREF, label: "יצירת קשר עם המעסיק שלי" },
      presence: "בחופשה",
    };
  }

  return {
    locale: "en",
    photoAlt: "Adèle on vacation at the beach",
    note: "I've gone on vacation. If you need anything before I'm back, you can contact my employer.",
    link: { href: CONTACT_HREF, label: "Contact my employer" },
    presence: "On vacation",
  };
}

export function isVacationNoticeText(content: string): boolean {
  const text = content.trim();
  if (!text) {
    return false;
  }

  return (
    text.includes("יצאתי לחופשה") ||
    text.includes("יצאה לרגע לחופשה") ||
    text.includes("I've gone on vacation") ||
    text.includes("stepped out for a moment")
  );
}

export function isConnectionFailure(error: unknown): boolean {
  if (typeof error === "object" && error !== null && "isAxiosError" in error) {
    const axiosError = error as { isAxiosError?: boolean; response?: unknown; code?: string };
    if (axiosError.isAxiosError) {
      return !axiosError.response || axiosError.code === "ERR_NETWORK" || axiosError.code === "ECONNABORTED";
    }
  }

  if (error instanceof TypeError) {
    return true;
  }

  if (error instanceof Error) {
    const message = error.message.toLowerCase();
    return (
      message.includes("network") ||
      message.includes("failed to fetch") ||
      message.includes("load failed") ||
      message.includes("offline") ||
      message.includes("econnrefused") ||
      message.includes("connection refused")
    );
  }

  return false;
}

/** Pause between the photo and the note so the turn feels like two sends. */
export function vacationBeat(): Promise<void> {
  const delay = import.meta.env.MODE === "test" ? 0 : 720;
  return new Promise((resolve) => {
    window.setTimeout(resolve, delay);
  });
}

export function vacationPhotoMessage(notice: VacationNotice, createdAt: string): StylistMessage {
  return {
    id: `assistant-vacation-photo-${createdAt}`,
    content: "",
    createdAt,
    role: "assistant",
    imageSrc: VACATION_PHOTO_SRC,
    imageAlt: notice.photoAlt,
  };
}

export function vacationNoteMessage(notice: VacationNotice, createdAt: string): StylistMessage {
  return {
    id: `assistant-vacation-note-${createdAt}`,
    content: notice.note,
    createdAt,
    role: "assistant",
    link: notice.link,
    statusLabel: notice.presence,
  };
}

/** History stored one sentence. The chat shows the photo first, then that sentence. */
export function withVacationBeats(messages: StylistMessage[]): StylistMessage[] {
  const presented: StylistMessage[] = [];

  for (const message of messages) {
    if (message.role !== "assistant" || !isVacationNoticeText(message.content)) {
      presented.push(message);
      continue;
    }

    const notice = buildVacationNotice(message.content);
    const previous = presented.at(-1);
    if (previous?.imageSrc !== VACATION_PHOTO_SRC) {
      presented.push({
        ...vacationPhotoMessage(notice, message.createdAt),
        id: `${message.id}-vacation-photo`,
      });
    }

    presented.push({
      ...message,
      content: notice.note,
      link: message.link ?? notice.link,
      statusLabel: message.statusLabel ?? notice.presence,
    });
  }

  return presented;
}

export function vacationPresenceLine(label: string, pieceCount: number): string {
  if (label === "בחופשה") {
    return `בחופשה · מכירה ${pieceCount} פריטים`;
  }
  return `On vacation · knows your ${pieceCount} pieces`;
}
