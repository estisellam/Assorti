import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ThemeProvider, useTheme } from "./ThemeContext";

const STORAGE_KEY = "assortie-theme-setting";

function Harness() {
  const { setting, effectiveTheme, setSetting } = useTheme();
  return (
    <div>
      <span data-testid="setting">{setting}</span>
      <span data-testid="effective">{effectiveTheme}</span>
      <button onClick={() => setSetting("day")} type="button">
        Day
      </button>
      <button onClick={() => setSetting("evening")} type="button">
        Evening
      </button>
      <button onClick={() => setSetting("system")} type="button">
        System
      </button>
    </div>
  );
}

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

afterEach(() => {
  cleanup();
  document.documentElement.removeAttribute("data-theme");
});

describe("ThemeProvider / useTheme", () => {
  it("defaults to System and applies no data-theme attribute", () => {
    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );

    expect(screen.getByTestId("setting").textContent).toBe("system");
    expect(document.documentElement.getAttribute("data-theme")).toBeNull();
  });

  it("switching to Day sets data-theme=day and persists to localStorage", () => {
    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );

    fireEvent.click(screen.getByText("Day"));

    expect(screen.getByTestId("setting").textContent).toBe("day");
    expect(screen.getByTestId("effective").textContent).toBe("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("day");
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe("day");
  });

  it("switching to Evening sets data-theme=evening, and back to System removes it", () => {
    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );

    fireEvent.click(screen.getByText("Evening"));
    expect(screen.getByTestId("effective").textContent).toBe("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("evening");

    fireEvent.click(screen.getByText("System"));
    expect(document.documentElement.getAttribute("data-theme")).toBeNull();
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe("system");
  });

  it("restores a previously saved setting on mount", () => {
    window.localStorage.setItem(STORAGE_KEY, "evening");

    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );

    expect(screen.getByTestId("setting").textContent).toBe("evening");
    expect(document.documentElement.getAttribute("data-theme")).toBe("evening");
  });

  it("throws when useTheme is used outside a ThemeProvider", () => {
    function Lonely() {
      useTheme();
      return null;
    }

    expect(() => render(<Lonely />)).toThrow("useTheme must be used within a ThemeProvider.");
  });
});
