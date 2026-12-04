import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { InviteLinkCard } from "./InviteLinkCard";
import { useAuth } from "../../contexts/AuthContext";

vi.mock("../../contexts/AuthContext", () => ({ useAuth: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("InviteLinkCard", () => {
  it("shows the link the owner generated", async () => {
    vi.mocked(useAuth).mockReturnValue({
      createInvite: vi.fn().mockResolvedValue({
        invite_url: "http://localhost:5173/register?invite=abc",
        expires_at: "2026-12-16T00:00:00Z",
      }),
    } as unknown as ReturnType<typeof useAuth>);

    render(<InviteLinkCard />);
    fireEvent.click(screen.getByRole("button", { name: "Create invite link" }));

    expect(await screen.findByLabelText("Invite link")).toHaveProperty(
      "value",
      "http://localhost:5173/register?invite=abc",
    );
    expect(screen.getByText("Expires 16 December 2026.")).toBeTruthy();
  });
});
