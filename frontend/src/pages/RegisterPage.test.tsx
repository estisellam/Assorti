import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RegisterPage } from "./RegisterPage";
import { useAuth } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";

vi.mock("../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function mockAuth(registerWithInvite = vi.fn().mockResolvedValue(undefined)): void {
  vi.mocked(useAuth).mockReturnValue({
    isAuthenticated: false,
    isInitializing: false,
    registerWithInvite,
  } as unknown as ReturnType<typeof useAuth>);
}

describe("RegisterPage invite link", () => {
  it("asks for an invite when the link has no token", () => {
    mockAuth();
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/register"]}>
          <RegisterPage />
        </MemoryRouter>
      </ThemeProvider>,
    );

    expect(screen.getByRole("heading", { name: "Invite required" })).toBeTruthy();
    expect(screen.queryByLabelText("Password")).toBeNull();
  });

  it("signs the recipient up through the invite token", async () => {
    const registerWithInvite = vi.fn().mockResolvedValue(undefined);
    mockAuth(registerWithInvite);
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/register?invite=invite-token"]}>
          <RegisterPage />
        </MemoryRouter>
      </ThemeProvider>,
    );

    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Guest" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "guest@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(registerWithInvite).toHaveBeenCalledWith("invite-token", {
      email: "guest@example.com",
      password: "password123",
      display_name: "Guest",
    });
  });
});
