import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as authService from "../services/authService";
import { clearImageToken, getCachedImageToken, refreshImageToken } from "./imageToken";

vi.mock("../services/authService", () => ({ getImageToken: vi.fn() }));

describe("imageToken cache", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.useFakeTimers();
    clearImageToken();
  });

  afterEach(() => {
    clearImageToken();
    vi.useRealTimers();
  });

  it("has no cached token until a refresh succeeds", () => {
    expect(getCachedImageToken()).toBeNull();
  });

  it("caches the token returned by the backend", async () => {
    vi.mocked(authService.getImageToken).mockResolvedValue({ token: "scoped-token", expires_in: 900 });

    await refreshImageToken();

    expect(getCachedImageToken()).toBe("scoped-token");
  });

  it("treats the cached token as gone once its expiry has passed", async () => {
    vi.mocked(authService.getImageToken).mockResolvedValue({ token: "scoped-token", expires_in: 60 });

    await refreshImageToken();
    vi.advanceTimersByTime(61_000);

    expect(getCachedImageToken()).toBeNull();
  });

  it("swallows a failed refresh instead of throwing", async () => {
    vi.mocked(authService.getImageToken).mockRejectedValue(new Error("network down"));

    await expect(refreshImageToken()).resolves.toBeUndefined();
    expect(getCachedImageToken()).toBeNull();
  });

  it("clearImageToken removes any cached token", async () => {
    vi.mocked(authService.getImageToken).mockResolvedValue({ token: "scoped-token", expires_in: 900 });
    await refreshImageToken();

    clearImageToken();

    expect(getCachedImageToken()).toBeNull();
  });
});
