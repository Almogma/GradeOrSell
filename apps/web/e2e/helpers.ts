import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, type TestType } from "@playwright/test";

export const password = "correct horse battery";

export async function register(page: Page) {
  const email = `e2e-${crypto.randomUUID()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Your name").fill("Ada");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(
    page.getByRole("heading", { name: "Start with your first collection" }),
  ).toBeVisible();
  return email;
}

/** From the sidebar, or on a phone from its menu of all pages. */
export async function openPage(page: Page, name: string) {
  const more = page.getByRole("button", { name: "More", exact: true });
  const link = page.getByRole("navigation", { name: "Main" }).getByRole("link", { name });
  if (await more.isVisible()) {
    await more.click();
    await page.getByRole("dialog").getByRole("link", { name, exact: true }).click();
  } else {
    await link.click();
  }
}

export async function expectAccessible(page: Page) {
  // The title arrives a moment after a page that was opened by a link.
  await expect(page).toHaveTitle(/\S/);
  // With the whole page in the window. Otherwise the bar at the bottom of a phone covers half of
  // whatever a user can scroll away from it, and that counts as a target that is too small.
  const size = page.viewportSize();
  const heightOfPage = () => page.evaluate(() => document.documentElement.scrollHeight);
  // The size of targets is the one automatic rule of WCAG 2.2, and axe leaves it off by itself.
  const axe = new AxeBuilder({ page }).options({ rules: { "target-size": { enabled: true } } });
  let height: number;
  let violations: Awaited<ReturnType<AxeBuilder["analyze"]>>["violations"];
  do {
    height = Math.max(size?.height ?? 0, await heightOfPage());
    if (size) await page.setViewportSize({ ...size, height });
    ({ violations } = await axe.analyze());
    // A part that loaded in the meantime made the page longer, so the bar covered some of it.
  } while (size && (await heightOfPage()) > height);
  if (size) await page.setViewportSize(size);
  expect(violations.map((item) => `${item.id}: ${item.nodes[0]?.html}`)).toEqual([]);
}

export async function expectNoSidewaysScroll(page: Page) {
  // By the screen of the device. The window of an emulated phone grows with a page that is too wide.
  const screen = page.viewportSize()?.width ?? 0;
  const [content, window] = await page.evaluate(() => [
    document.documentElement.scrollWidth,
    innerWidth,
  ]);
  expect(content).toBeLessThanOrEqual(screen);
  expect(window).toBeLessThanOrEqual(screen);
}

/** A blocked script or an unhandled exception fails the test that caused it. */
export function failOnPageErrors(test: TestType<{ page: Page }, object>) {
  let problems: string[];
  test.beforeEach(({ page }) => {
    problems = [];
    page.on("pageerror", (error) => problems.push(error.message));
    page.on("console", (message) => {
      const text = message.text();
      if (message.type() === "error" && !text.startsWith("Failed to load resource")) {
        problems.push(text);
      }
    });
  });
  test.afterEach(() => expect(problems).toEqual([]));
}
