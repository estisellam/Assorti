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
  terms_accepted_at: "2026-01-02T00:00:00Z",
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
    expect((screen.getByLabelText("Birth day") as HTMLSelectElement).value).toBe("");
    expect((screen.getByLabelText("Birth month") as HTMLSelectElement).value).toBe("");
    expect((screen.getByLabelText("Birth year") as HTMLSelectElement).value).toBe("");
    expect((screen.getByRole("button", { name: "Clear" }) as HTMLButtonElement).disabled).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    await waitFor(() => expect(onSave).toHaveBeenCalledOnce());
    expect(onSave.mock.calls[0][0].birthDate).toBe("");
  });

  it("composes a valid birth date from day/month/year and clears it", async () => {
    const onSave = renderForm();
    fireEvent.change(screen.getByLabelText("Birth day"), { target: { value: "14" } });
    fireEvent.change(screen.getByLabelText("Birth month"), { target: { value: "05" } });
    fireEvent.change(screen.getByLabelText("Birth year"), { target: { value: "1990" } });

    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    await waitFor(() => expect(onSave).toHaveBeenCalledOnce());
    expect(onSave.mock.calls[0][0].birthDate).toBe("1990-05-14");

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect((screen.getByLabelText("Birth day") as HTMLSelectElement).value).toBe("");
  });

  it("rejects an invalid (impossible) birth date without saving", () => {
    const onSave = renderForm();
    fireEvent.change(screen.getByLabelText("Birth day"), { target: { value: "31" } });
    fireEvent.change(screen.getByLabelText("Birth month"), { target: { value: "02" } });
    fireEvent.change(screen.getByLabelText("Birth year"), { target: { value: "1990" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    expect(screen.getByText(/real birth date/)).toBeTruthy();
    expect(onSave).not.toHaveBeenCalled();
  });
});
