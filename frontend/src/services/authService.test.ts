import { beforeEach, describe, expect, it, vi } from "vitest";

import { http } from "./http";
import {
  changePassword,
  deleteAccount,
  updateProfile,
  updateStylePreferences,
} from "./authService";

vi.mock("./http", () => ({ http: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

describe("authService account management", () => {
  beforeEach(() => vi.clearAllMocks());

  it("updates the profile via PUT /auth/me", async () => {
    const payload = {
      email: "ada@example.com", first_name: "Ada", last_name: "Lovelace", phone: "",
      birth_date: "", gender: "", address: "", city: "Lyon", postal_code: "", bio: "",
    };
    vi.mocked(http.put).mockResolvedValueOnce({ data: { id: "user-1" } });

    const result = await updateProfile(payload);

    expect(http.put).toHaveBeenCalledWith("/auth/me", payload);
    expect(result).toEqual({ id: "user-1" });
  });

  it("updates style preferences via PUT /auth/me/style-preferences", async () => {
    const payload = { brands: ["COS"], colors: [], occasions: [], seasons: [], styles: [] };
    vi.mocked(http.put).mockResolvedValueOnce({ data: { id: "user-1" } });

    await updateStylePreferences(payload);

    expect(http.put).toHaveBeenCalledWith("/auth/me/style-preferences", payload);
  });

  it("changes the password via PUT /auth/me/password", async () => {
    vi.mocked(http.put).mockResolvedValueOnce({ data: undefined });

    await changePassword({ current_password: "old-pass", new_password: "new-pass" });

    expect(http.put).toHaveBeenCalledWith("/auth/me/password", {
      current_password: "old-pass", new_password: "new-pass",
    });
  });

  it("deletes the account via DELETE /auth/me", async () => {
    vi.mocked(http.delete).mockResolvedValueOnce({ data: undefined });

    await deleteAccount();

    expect(http.delete).toHaveBeenCalledWith("/auth/me");
  });
});
