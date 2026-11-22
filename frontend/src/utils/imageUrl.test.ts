import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as authService from "../services/authService";
import { clearImageToken, refreshImageToken } from "./imageToken";
import { resolveMediaUrl } from "./imageUrl";

vi.mock("../services/authService", () => ({ getImageToken: vi.fn() }));

describe("resolveMediaUrl", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    clearImageToken();
  });

  afterEach(() => {
    clearImageToken();
  });

  it("returns null for a missing path", () => {
    expect(resolveMediaUrl(null)).toBeNull();
  });

  it("passes already-absolute URLs through unchanged", () => {
    expect(resolveMediaUrl("https://cdn.example.test/garment.jpg")).toBe(
      "https://cdn.example.test/garment.jpg",
    );
  });

  it("builds an absolute /uploads URL without a token when none is cached", () => {
    const url = resolveMediaUrl("/uploads/clothing-items/user-1/garment.jpg");
    expect(url).toBe("http://127.0.0.1:8000/uploads/clothing-items/user-1/garment.jpg");
  });

  it("appends the cached image token to /uploads URLs so <img> tags authenticate", async () => {
    vi.mocked(authService.getImageToken).mockResolvedValue({ token: "scoped-token", expires_in: 900 });
    await refreshImageToken();

    const url = resolveMediaUrl("/uploads/clothing-items/user-1/garment.jpg");

    expect(url).toBe(
      "http://127.0.0.1:8000/uploads/clothing-items/user-1/garment.jpg?token=scoped-token",
    );
  });

  it("does not append a token to non-uploads paths", async () => {
    vi.mocked(authService.getImageToken).mockResolvedValue({ token: "scoped-token", expires_in: 900 });
    await refreshImageToken();

    const url = resolveMediaUrl("/other/path.jpg");

    expect(url).toBe("http://127.0.0.1:8000/other/path.jpg");
  });
});
