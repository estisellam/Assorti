import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Sidebar } from "./Sidebar";
import { useAuth } from "../../contexts/AuthContext";
import { ThemeProvider } from "../../contexts/ThemeContext";

vi.mock("../../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(cleanup);

describe("Sidebar", () => {
  it("links the display name to the profile page with an accessible name", () => {
    vi.mocked(useAuth).mockReturnValue({
      logout: vi.fn(),
      user: { display_name: "Ada Test", avatar_url: null },
    } as unknown as ReturnType<typeof useAuth>);
    render(
      <ThemeProvider>
        <MemoryRouter>
          <Sidebar />
        </MemoryRouter>
      </ThemeProvider>,
    );

    const profileLink = screen.getByRole("link", { name: "Ada Test, view profile" });
    expect(profileLink.getAttribute("href")).toBe("/profile");
    expect(screen.getByRole("button", { name: "Log out" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Accessibility" })).toBeTruthy();
  });
});
