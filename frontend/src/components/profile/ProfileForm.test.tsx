import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProfileForm, getInitialProfileValues } from "./ProfileForm";
import type { User } from "../../types/auth";

afterEach(cleanup);

const user: User = {
  id: "u1",
  email: "ada@example.com",
  display_name: "Ada Test",
  avatar_url: null,
  style_preferences: null,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: null,
};

function renderForm(onSave = vi.fn().mockResolvedValue(undefined)) {
  render(
    <ProfileForm onChange={vi.fn()} onSave={onSave} user={user} values={getInitialProfileValues(user)} />,
  );
  return onSave;
}

describe("ProfileForm birth date", () => {
  it("starts empty (no today default) and saves an empty birth date", async () => {
    const onSave = renderForm();
    const input = screen.getByLabelText("Birth Date") as HTMLInputElement;
    expect(input.value).toBe("");
    expect(input.type).toBe("text");

    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    await waitFor(() => expect(onSave).toHaveBeenCalledOnce());
    expect(onSave.mock.calls[0][0].birthDate).toBe("");
  });

  it("rejects an invalid birth date without saving", () => {
    const onSave = renderForm();
    fireEvent.change(screen.getByLabelText("Birth Date"), { target: { value: "1990-13-45" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    expect(screen.getByText(/YYYY-MM-DD/)).toBeTruthy();
    expect(onSave).not.toHaveBeenCalled();
  });
});
