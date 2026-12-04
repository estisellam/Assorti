import { expect, type Page } from "@playwright/test";

const API = "http://127.0.0.1:8000/api/v1";

interface TokenResponse {
  access_token: string;
}

interface InviteResponse {
  invite_url: string;
}

export async function createOwnerToken(): Promise<string> {
  const stamp = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const email = `owner-${stamp}@example.com`;
  const password = "password123";
  const registered = await fetch(`${API}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email,
      password,
      display_name: "E2E Owner",
    }),
  });
  if (!registered.ok) {
    throw new Error(`Owner registration failed: ${registered.status} ${await registered.text()}`);
  }

  const login = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!login.ok) {
    throw new Error(`Owner login failed: ${login.status} ${await login.text()}`);
  }
  const token = (await login.json()) as TokenResponse;
  return token.access_token;
}

export async function invitePath(ownerToken: string): Promise<string> {
  const created = await fetch(`${API}/auth/invites`, {
    method: "POST",
    headers: { Authorization: `Bearer ${ownerToken}` },
  });
  if (!created.ok) {
    throw new Error(`Invite creation failed: ${created.status} ${await created.text()}`);
  }
  const invite = (await created.json()) as InviteResponse;
  const token = new URL(invite.invite_url).searchParams.get("invite");
  if (!token) {
    throw new Error("Invite link did not include a token.");
  }
  return `/register?invite=${encodeURIComponent(token)}`;
}

export async function registerFromInvite(page: Page, path: string): Promise<void> {
  const stamp = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  await page.goto(path);
  await page.getByLabel("Display name").fill("E2E Guest");
  await page.getByLabel("Email").fill(`guest-${stamp}@example.com`);
  await page.getByLabel("Password").fill("password123");
  await page.getByRole("button", { name: "Create account" }).click();
}

export async function acceptConsent(page: Page): Promise<void> {
  const checkbox = page.getByRole("checkbox", { name: "I agree to the terms of use." });
  await expect(checkbox).toBeVisible();
  await checkbox.check();
  await page.getByRole("button", { name: "Agree and continue" }).click();
  await expect(page.getByRole("heading", { name: "Agree to the terms" })).toBeHidden();
}
