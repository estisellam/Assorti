import { describe, expect, it } from "vitest";

import type { StylistMessage } from "../../types/stylist";
import {
  buildVacationNotice,
  isConnectionFailure,
  isVacationNoticeText,
  vacationPresenceLine,
  withVacationBeats,
} from "./vacationNotice";

describe("vacation notice", () => {
  it("speaks Hebrew when the user wrote in Hebrew", () => {
    const notice = buildVacationNotice("מה ללבוש היום?");
    expect(notice.note).toMatch(/יצאתי לחופשה/);
    expect(notice.note).toMatch(/מעסיק/);
    expect(notice.link.href).toContain("/accessibility");
  });

  it("speaks English otherwise, and puts the photo before a stored vacation sentence", () => {
    const notice = buildVacationNotice("I have a business meeting.");
    expect(notice.note).toMatch(/contact my employer/i);
    const stored: StylistMessage = {
      id: "saved-1",
      role: "assistant",
      content: "I've gone on vacation. If you need anything before I'm back, you can contact my employer.",
      createdAt: "2026-12-02T12:00:00.000Z",
    };
    const presented = withVacationBeats([stored]);
    expect(presented[0]?.imageSrc).toBe("/brand/adele-vacation.jpg");
    expect(presented[1]?.link?.label).toBe("Contact my employer");
    expect(isVacationNoticeText(stored.content)).toBe(true);
  });

  it("treats a dropped connection as a connection failure and leaves other errors alone", () => {
    expect(isConnectionFailure(new TypeError("Failed to fetch"))).toBe(true);
    expect(isConnectionFailure({ isAxiosError: true, response: undefined })).toBe(true);
    expect(isConnectionFailure(new Error("Adèle could not complete this reply."))).toBe(false);
    expect(vacationPresenceLine("On vacation", 2)).toBe("On vacation · knows your 2 pieces");
  });
});
