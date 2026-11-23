import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Sidebar } from "./Sidebar";
import { useAuth } from "../../contexts/AuthContext";
import { ThemeProvider } from "../../contexts/ThemeContext";

vi.mock("../../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(cleanup);

describe("Sidebar profile link", () => {
  it("keeps the display name and 'View profile' as separate stacked lines", () => {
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

    expect(screen.getByRole("link", { name: "Ada Test, view profile" })).toBeTruthy();
    expect(screen.getByText("Ada Test").parentElement).toBe(screen.getByText("View profile").parentElement);

    // Regression: inline spans ran together ("…stView profile"); block elements always stack.
    expect(screen.getByText("Ada Test").tagName).toBe("DIV");
    expect(screen.getByText("View profile").tagName).toBe("DIV");
  });
});
