import path from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test } from "@playwright/test";

import { acceptConsent, createOwnerToken, invitePath, registerFromInvite } from "./helpers";

const garmentPhoto = path.join(
  path.dirname(fileURLToPath(import.meta.url)),
  "fixtures",
  "garment.png",
);

let ownerToken = "";

test.beforeAll(async () => {
  ownerToken = await createOwnerToken();
});

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    window.localStorage.removeItem("assorti.locale");
    window.localStorage.removeItem("assorte.accessToken");
  });
});

test("register shows onboarding when the wardrobe is empty", async ({ page }) => {
  await registerFromInvite(page, await invitePath(ownerToken));
  await acceptConsent(page);
  await expect(page.getByRole("heading", { name: "Add your first piece" })).toBeVisible();
});

test("an uploaded garment photo appears in the wardrobe", async ({ page }) => {
  await registerFromInvite(page, await invitePath(ownerToken));
  await acceptConsent(page);
  await page.getByRole("button", { name: "Add a piece" }).click();
  await page.locator('input[type="file"]').setInputFiles(garmentPhoto);
  await page.getByRole("button", { name: "Analyze photo" }).click();
  const grid = page.getByRole("region", { name: "Clothing items" });
  await expect(grid.getByRole("heading", { name: "New item" })).toBeVisible();
  await expect(grid.getByRole("img", { name: "New item" })).toBeVisible();
});

test("a message to Adèle shows a reply in the chat", async ({ page }) => {
  await registerFromInvite(page, await invitePath(ownerToken));
  await acceptConsent(page);
  await page.getByRole("link", { name: "Adèle" }).click();

  const message = "What should I wear today?";
  const log = page.getByRole("log");
  const before = await log.locator("p").count();
  await page.getByRole("textbox", { name: "Message Adèle" }).fill(message);
  await page.getByRole("button", { name: "Send" }).click();

  await expect(log.getByText(message)).toBeVisible();
  await expect.poll(async () => log.locator("p").count(), { timeout: 90_000 }).toBeGreaterThan(before + 1);
  const reply = log.locator("p").last();
  await expect(reply).not.toHaveText(message);
  await expect(reply).not.toBeEmpty();
});

test("switching language changes the page direction", async ({ page }) => {
  await registerFromInvite(page, await invitePath(ownerToken));
  await acceptConsent(page);

  await page.getByRole("button", { name: "עב" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "הוסיפו את הפריט הראשון" })).toBeVisible();

  await page.getByRole("button", { name: "EN" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByRole("heading", { name: "Add your first piece" })).toBeVisible();
});

test("first login asks for consent before the rest of the app", async ({ page }) => {
  await registerFromInvite(page, await invitePath(ownerToken));
  await expect(page.getByRole("heading", { name: "Agree to the terms" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Agree and continue" })).toBeDisabled();
  await page.getByRole("checkbox", { name: "I agree to the terms of use." }).check();
  await page.getByRole("button", { name: "Agree and continue" }).click();
  await expect(page.getByRole("heading", { name: "Add your first piece" })).toBeVisible();
});
