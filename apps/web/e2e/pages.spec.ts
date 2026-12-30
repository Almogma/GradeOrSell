import { expect, test, type Page, type Route } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, failOnPageErrors, register } from "./helpers";
import { appPages, everyAddress, otherPages, pagesOnDisk } from "./pages";
import { fillUntidily, send, startImport } from "./untidy-collection";

failOnPageErrors(test);
test.describe.configure({ mode: "parallel" });

/** A page has its data once nothing is loading and no placeholder is left. */
export async function settled(page: Page) {
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".animate-pulse")).toHaveCount(0);
  await page.waitForLoadState("networkidle");
}

/** Lists of sets come from a price source, and none is on here. That is said on the page. */
const hasNoChecklist = (address: string) => address.includes("/set?");

/** What the person would see as broken, although nothing failed. */
async function expectSound(page: Page, address: string) {
  const notices = page.getByRole("main").getByRole("alert");
  await expect.soft(notices, address).toHaveCount(hasNoChecklist(address) ? 1 : 0);
  const text = await page.getByRole("main").innerText();
  expect.soft(text, address).not.toMatch(/\bNaN\b|undefined|Invalid Date|\[object|Infinity|∞/);
}

/** What they show at first comes with the page. */
const worksWithoutData = new Set(["/scan", "/submissions/import"]);

test("the list of pages is complete", () => {
  const listed = Object.keys(appPages).map((path) => `(app)${path && `/${path}`}`);
  expect(pagesOnDisk()).toEqual([...listed, ...otherPages].sort());
});

for (const [language, theme] of [
  ["en", "light"],
  ["he", "dark"],
] as const) {
  test(`every page opens with an untidy collection, ${language} and ${theme}`, async ({ page }) => {
    test.setTimeout(240_000);
    await register(page);
    const filled = await fillUntidily(page);
    const importPage = await startImport(page);
    const { preferences } = await send<{ preferences: object }>(page, "GET", "/me");
    await send(page, "PATCH", "/me/preferences", { ...preferences, locale: language, theme });
    await page.context().addCookies(
      Object.entries({ gos_locale: language, gos_theme: theme }).map(([name, value]) => ({
        name,
        value,
        url: new URL("/", page.url()).href,
      })),
    );
    const failed: string[] = [];
    page.on("response", (response) => {
      if (response.status() >= 400) failed.push(`${response.status()} ${response.url()}`);
    });
    for (const address of everyAddress({ ...filled, importPage })) {
      await test.step(address, async () => {
        await page.goto(address);
        await expect(page.locator("html")).toHaveAttribute("lang", language);
        await settled(page);
        await expectSound(page, address);
        await expectNoSidewaysScroll(page);
        await expectAccessible(page);
      });
    }
    expect(failed.filter((answer) => !/404 .*\/checklists\/set\?/.test(answer))).toEqual([]);
  });
}

test("every page says that the server does not answer, and recovers", async ({ page }) => {
  test.setTimeout(240_000);
  await register(page);
  const filled = await fillUntidily(page);
  const importPage = await startImport(page);
  const refuse = (route: Route) =>
    // Not asked again by itself, unlike what a server that restarts answers.
    route.fulfill({ status: 429, json: { error: { code: "rate_limited", message: "" } } });
  for (const address of everyAddress({ ...filled, importPage })) {
    await test.step(address, async () => {
      await page.route("**/api/v1/**", refuse);
      await page.goto(address);
      await expect.soft(page.getByRole("heading", { level: 1 }), address).toBeVisible();
      await page.waitForLoadState("networkidle");
      await expect.soft(page.locator(".animate-pulse"), address).toHaveCount(0);
      const notices = page.getByRole("main").getByRole("alert");
      if (!worksWithoutData.has(new URL(page.url()).pathname))
        await expect.soft(notices.first(), address).toBeVisible();
      await page.unroute("**/api/v1/**", refuse);
      const again = notices.getByRole("button", { name: "Try again" });
      await expect(async () => {
        // One of them can go away by itself, when another asked for the same.
        if (await again.count()) await again.first().click({ timeout: 1000 });
        await page.waitForLoadState("networkidle");
        await expect(again).toHaveCount(0, { timeout: 100 });
      })
        .toPass({ timeout: 8000 })
        .catch(() => undefined);
      await expect.soft(notices, address).toHaveCount(hasNoChecklist(address) ? 1 : 0);
    });
  }
});
