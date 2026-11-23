import { describe, expect, it } from "vitest";

import { getTimeOfDayGreeting } from "./format";

describe("getTimeOfDayGreeting", () => {
  it("returns Good morning before noon", () => {
    expect(getTimeOfDayGreeting(new Date(2026, 0, 1, 9, 0))).toBe("Good morning");
  });

  it("returns Good afternoon between noon and 6pm", () => {
    expect(getTimeOfDayGreeting(new Date(2026, 0, 1, 14, 0))).toBe("Good afternoon");
  });

  it("returns Good evening after 6pm", () => {
    expect(getTimeOfDayGreeting(new Date(2026, 0, 1, 20, 0))).toBe("Good evening");
  });
});
