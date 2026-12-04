import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useAuth } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { ConsentPage } from "./ConsentPage";
import { ConsentGate } from "../routes/ConsentGate";

vi.mock("../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("ConsentPage", () => {
  it("blocks continuation until the terms are accepted", async () => {
    const acceptTerms = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useAuth).mockReturnValue({
      acceptTerms,
      logout: vi.fn(),
    } as unknown as ReturnType<typeof useAuth>);

    render(
      <ThemeProvider>
        <ConsentPage />
      </ThemeProvider>,
    );

    const continueButton = screen.getByRole("button", { name: "Agree and continue" });
    expect((continueButton as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(continueButton);
    expect(acceptTerms).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("checkbox", { name: "I agree to the terms of use." }));
    fireEvent.click(screen.getByRole("button", { name: "Agree and continue" }));
    expect(acceptTerms).toHaveBeenCalledOnce();
  });
});

describe("ConsentGate", () => {
  it("shows the terms before the rest of the app on first login", () => {
    vi.mocked(useAuth).mockReturnValue({
      user: { terms_accepted_at: null },
      acceptTerms: vi.fn(),
      logout: vi.fn(),
    } as unknown as ReturnType<typeof useAuth>);

    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route element={<ConsentGate />}>
              <Route path="/" element={<h1>Wardrobe home</h1>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </ThemeProvider>,
    );

    expect(screen.getByRole("heading", { name: "Agree to the terms" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Wardrobe home" })).toBeNull();
  });

  it("lets the user through after the terms are accepted", () => {
    vi.mocked(useAuth).mockReturnValue({
      user: { terms_accepted_at: "2026-12-02T00:00:00Z" },
      acceptTerms: vi.fn(),
      logout: vi.fn(),
    } as unknown as ReturnType<typeof useAuth>);

    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route element={<ConsentGate />}>
              <Route path="/" element={<h1>Wardrobe home</h1>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </ThemeProvider>,
    );

    expect(screen.getByRole("heading", { name: "Wardrobe home" })).toBeTruthy();
  });
});
