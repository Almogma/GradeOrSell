import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, failOnPageErrors, register } from "./helpers";

failOnPageErrors(test);

/**
 * An administrator is made on the server, never in a browser (see CONTRIBUTING.md). Without one,
 * this fails on CI, so that the page of the system does not go untested unnoticed.
 */
const { E2E_ADMIN_EMAIL: adminEmail = "", E2E_ADMIN_PASSWORD: adminPassword = "" } = process.env;
test.skip(!adminEmail && !process.env.CI, "Needs E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD");

test("an administrator sees the server, starts work and manages plans", async ({
  page,
  browser,
}) => {
  // Somebody whose plan can be changed.
  const other = await browser.newContext();
  const email = await register(await other.newPage());

  await page.goto("/login");
  await page.getByLabel("Email").fill(adminEmail);
  await page.getByLabel("Password").fill(adminPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL("/");
  await page.goto("/admin");
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { name: "System", level: 1 })).toBeVisible();
  for (const part of ["Data sources", "Look-ups from the card page", "Storage", "Recent jobs"])
    await expect(main.getByRole("heading", { name: part })).toBeVisible();
  await expect(main.getByText("Database size")).toBeVisible();
  await expect(main.getByText(/^Set GOS_/).first()).toBeVisible();
  await expect(page.locator(".animate-pulse")).toHaveCount(0);
  await expect(main.getByRole("alert")).toHaveCount(0);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await main.getByRole("button", { name: "Check for notifications" }).click();
  await expect(main.getByText("Started. The result appears below in a moment.")).toBeVisible();

  // Its own name, because the phone and the desktop use the same server at the same time.
  const name = `Small ${crypto.randomUUID().slice(0, 8)}`;
  const dialog = page.getByRole("dialog");
  await main.getByRole("button", { name: "Add a plan" }).click();
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByLabel("Most cards and products").fill("1000");
  await dialog.getByLabel("The assistant", { exact: true }).uncheck();
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  const plan = main.getByRole("listitem").filter({ hasText: name }).first();
  await expect(plan).toContainText("1,000");
  await expect(plan).toContainText("Not included: The assistant");

  await main.getByLabel("Find by name or email").fill(email);
  const choice = main.getByLabel(`Plan of ${email}`);
  await choice.selectOption({ label: name });
  await expect(choice).toBeEnabled();
  await page.reload();
  await main.getByLabel("Find by name or email").fill(email);
  await expect(choice.locator("option:checked")).toHaveText(name);
  const theirs = await other.newPage();
  await theirs.goto("/settings");
  await expect(theirs.getByRole("main")).toContainText("0 of 1,000");
  await expect(theirs.getByRole("main")).toContainText("Not included: The assistant");
  await other.close();

  await plan.getByRole("button", { name: `Change ${name}` }).click();
  await dialog.getByRole("button", { name: "Delete this plan" }).click();
  await expect(main.getByText(name)).toHaveCount(0);

  // A job that failed can be started again. None fails here, so one is made up.
  await page.route("**/api/v1/admin/system", async (route) => {
    const response = await route.fetch();
    const status = await response.json();
    const job = {
      id: "00000000-0000-4000-8000-000000000001",
      job: "pricing.sync",
      status: "failed",
      attempts: 3,
      started_at: new Date().toISOString(),
      finished_at: new Date().toISOString(),
      summary: "The source did not answer",
    };
    await route.fulfill({ response, json: { ...status, failed_jobs: [job] } });
  });
  const started: unknown[] = [];
  await page.route("**/api/v1/admin/jobs", async (route) => {
    started.push(route.request().postDataJSON());
    await route.fulfill({ status: 202, json: null });
  });
  await page.reload();
  const failed = main.getByRole("group", { name: "Failed in the last week" });
  await expect(failed).toContainText("The source did not answer");
  await failed.getByRole("button", { name: "Run again" }).click();
  await expect.poll(() => started).toEqual([{ job: "pricing.sync" }]);
  await page.unrouteAll({ behavior: "wait" });
});
