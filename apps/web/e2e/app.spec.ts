import { expect, test } from "@playwright/test";
import {
  expectAccessible,
  expectNoSidewaysScroll,
  failOnPageErrors,
  password,
  register,
} from "./helpers";

failOnPageErrors(test);

test("a signed-out visitor is sent to sign in", async ({ page }) => {
  await page.goto("/settings");
  await expect(page).toHaveURL("/login");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("register, manage a collection, sign out and back in", async ({ page }) => {
  const email = await register(page);
  await expectAccessible(page);

  await page.getByRole("button", { name: "Create collection" }).click();
  await expectAccessible(page);
  await page.getByLabel("Name").fill("One Piece grails");
  await page.getByRole("button", { name: "Create collection" }).click();
  await expect(page.getByRole("heading", { name: "One Piece grails" })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "New collection" }).click();
  await page.getByLabel("Name").fill("one piece GRAILS");
  await page.getByRole("button", { name: "Create collection" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "already have" })).toBeVisible();
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Edit One Piece grails" }).click();
  await page.getByLabel("Description").fill("Manga rares only");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Manga rares only")).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("wrong password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is wrong.")).toBeVisible();
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "One Piece grails" })).toBeVisible();

  await page.getByRole("button", { name: "Edit One Piece grails" }).click();
  await page.getByRole("button", { name: "Delete collection" }).click();
  await page.getByRole("button", { name: "Delete collection" }).click();
  await expect(page.getByRole("heading", { name: "Start with one collection" })).toBeVisible();
});

test("settings switch to Hebrew, right to left, and dark", async ({ page }) => {
  await register(page);
  await page.goto("/settings");
  await expect(page.getByLabel("Time zone")).toHaveValue("Asia/Jerusalem");
  await expectAccessible(page);

  await page.getByLabel("Language").selectOption("he");
  await page.getByLabel("Appearance").selectOption("dark");
  await page.getByLabel("Currency").selectOption("ILS");
  await page.getByRole("button", { name: "Save changes" }).click();

  await expect(page.getByRole("heading", { name: "הגדרות", level: 1 })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(12, 15, 21)");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "he");
  await expect(page.locator("select[name=currency]")).toHaveValue("ILS");
});

test("system status is hidden from ordinary users", async ({ page }) => {
  await register(page);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "This page does not exist" })).toBeVisible();
});

test("pages carry security headers", async ({ request }) => {
  const headers = (await request.get("/login")).headers();
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
  expect(headers["content-security-policy"]).not.toContain("unsafe-eval");
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["x-powered-by"]).toBeUndefined();
  expect(headers["server"]).toBeUndefined();
});
