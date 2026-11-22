import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider, useToast } from "./ToastContext";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

beforeEach(() => {
  vi.useFakeTimers();
});

function TriggerButton({ message, variant }: { message: string; variant?: "success" | "error" }) {
  const { showToast } = useToast();
  return (
    <button onClick={() => showToast(message, variant)} type="button">
      Trigger
    </button>
  );
}

describe("ToastProvider / useToast", () => {
  it("shows a success toast and auto-dismisses it after its duration", () => {
    render(
      <ToastProvider>
        <TriggerButton message="Outfit saved." />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByText("Trigger"));
    expect(screen.getByText("Outfit saved.")).toBeTruthy();

    act(() => {
      vi.advanceTimersByTime(1800);
    });

    expect(screen.queryByText("Outfit saved.")).toBeNull();
  });

  it("keeps an error toast visible longer than a success toast", () => {
    render(
      <ToastProvider>
        <TriggerButton message="Could not save." variant="error" />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByText("Trigger"));

    act(() => {
      vi.advanceTimersByTime(1800);
    });
    expect(screen.getByText("Could not save.")).toBeTruthy();

    act(() => {
      vi.advanceTimersByTime(2400);
    });
    expect(screen.queryByText("Could not save.")).toBeNull();
  });

  it("throws when useToast is used outside a ToastProvider", () => {
    function Lonely() {
      useToast();
      return null;
    }

    expect(() => render(<Lonely />)).toThrow("useToast must be used within a ToastProvider.");
  });
});
