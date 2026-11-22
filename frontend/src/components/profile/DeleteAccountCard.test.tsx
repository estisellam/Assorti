import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DeleteAccountCard } from "./DeleteAccountCard";
import { useAuth } from "../../contexts/AuthContext";

vi.mock("../../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(cleanup);

function mockAuth(deleteAccount: () => Promise<void>) {
  vi.mocked(useAuth).mockReturnValue({
    user: { email: "ada@example.com" },
    deleteAccount,
  } as unknown as ReturnType<typeof useAuth>);
}

describe("DeleteAccountCard confirmation gating", () => {
  it("does not call deleteAccount until the user types their email to confirm", () => {
    const deleteAccount = vi.fn().mockResolvedValue(undefined);
    mockAuth(deleteAccount);
    render(<DeleteAccountCard />);

    fireEvent.click(screen.getByRole("button", { name: "Delete Account" }));
    const deleteButton = screen.getByRole("button", { name: "Permanently Delete" }) as HTMLButtonElement;
    expect(deleteButton.disabled).toBe(true);

    fireEvent.click(deleteButton);
    expect(deleteAccount).not.toHaveBeenCalled();
  });

  it("calls deleteAccount once the typed email matches exactly", async () => {
    const deleteAccount = vi.fn().mockResolvedValue(undefined);
    mockAuth(deleteAccount);
    render(<DeleteAccountCard />);

    fireEvent.click(screen.getByRole("button", { name: "Delete Account" }));
    fireEvent.change(screen.getByLabelText("Confirm account deletion by typing your email"), {
      target: { value: "ada@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Permanently Delete" }));

    await waitFor(() => expect(deleteAccount).toHaveBeenCalledTimes(1));
  });

  it("surfaces an error and re-enables the button when deletion fails", async () => {
    const deleteAccount = vi.fn().mockRejectedValue(new Error("Server unavailable."));
    mockAuth(deleteAccount);
    render(<DeleteAccountCard />);

    fireEvent.click(screen.getByRole("button", { name: "Delete Account" }));
    fireEvent.change(screen.getByLabelText("Confirm account deletion by typing your email"), {
      target: { value: "ada@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Permanently Delete" }));

    expect(await screen.findByText("Server unavailable.")).toBeTruthy();
    const deleteButton = screen.getByRole("button", { name: "Permanently Delete" }) as HTMLButtonElement;
    expect(deleteButton.disabled).toBe(false);
  });
});
