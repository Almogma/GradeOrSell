import { expect, test, type Page } from "@playwright/test";
import { failOnPageErrors, register } from "./helpers";
import { fillUntidily } from "./untidy-collection";

failOnPageErrors(test);
test.describe.configure({ mode: "parallel" });

/** Every page with something to choose above a list, and whether it can be searched. */
const lists = {
  "/": false,
  "/cards": true,
  "/cards?view=grid&game=one-piece": true,
  "/worth-selling": true,
  "/worth-buying": true,
  "/opportunities": false,
  "/graded-prices": true,
  "/worth-grading": false,
  "/purchase-prices": true,
  "/alerts": false,
  "/games/one-piece": false,
};

/** Follows what the page asks of the server, to know when it is done and whether it was refused. */
function watch(page: Page) {
  const refused: string[] = [];
  let open = 0;
  const isAsked = (url: string) => url.includes("/api/v1/");
  page.on("request", (request) => isAsked(request.url()) && open++);
  page.on("requestfailed", (request) => isAsked(request.url()) && open--);
  page.on("requestfinished", (request) => isAsked(request.url()) && open--);
  page.on("response", (response) => {
    if (response.status() >= 400) refused.push(`${response.status()} ${response.url()}`);
  });
  const done = async () => {
    // Two frames, in which a choice becomes a request.
    await page.evaluate(
      () => new Promise((go) => requestAnimationFrame(() => requestAnimationFrame(go))),
    );
    await expect.poll(() => open, { intervals: [20, 50, 100] }).toBe(0);
    await expect(page.locator(".animate-pulse")).toHaveCount(0);
  };
  return { refused, done };
}

async function expectList(page: Page, what: string) {
  const main = page.getByRole("main");
  await expect.soft(main.getByRole("alert"), what).toHaveCount(0);
  expect.soft(await main.innerText(), what).not.toMatch(/\bNaN\b|undefined|Invalid Date/);
}

test("every choice above every list gives an answer", async ({ page }) => {
  test.setTimeout(240_000);
  await register(page);
  await fillUntidily(page);
  const { refused, done } = watch(page);
  let tried = 0;
  for (const address of Object.keys(lists)) {
    await test.step(address, async () => {
      await page.goto(address);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await done();
      const main = page.getByRole("main");
      const filters = main.getByRole("button", { name: /^Filters/ });
      if (await filters.isVisible()) await filters.click();
      const names = await main
        .locator("select:visible")
        .evaluateAll((all) =>
          (all as HTMLSelectElement[]).map((one) => one.labels[0]?.textContent ?? one.ariaLabel),
        );
      expect(names.length, address).toBeGreaterThan(0);
      for (const name of names) {
        const select = main.getByRole("combobox", { name: name!, exact: true }).first();
        const before = await select.inputValue();
        const values = await select
          .locator("option")
          .evaluateAll((all) => (all as HTMLOptionElement[]).map(({ value }) => value));
        for (const value of [...values.filter((one) => one !== before), before]) {
          await select.selectOption(value);
          await done();
          await expect(select).toHaveValue(value);
          await expectList(page, `${address} ${name}: ${value}`);
          tried++;
        }
      }
    });
  }
  // Fewer means that this test no longer finds them.
  expect(tried).toBeGreaterThan(120);
  expect(refused).toEqual([]);
});

test("every search takes any text, and is cleared again", async ({ page }) => {
  test.setTimeout(120_000);
  await register(page);
  await fillUntidily(page);
  const { refused, done } = watch(page);
  for (const [address, canSearch] of Object.entries(lists)) {
    if (!canSearch) continue;
    await page.goto(address);
    const field = page.getByRole("main").getByRole("searchbox");
    for (const text of ["נאמי", "100%", "_", "'; -- \\", '"<b>&amp;', "x".repeat(100), "🃏"]) {
      await field.fill(text);
      await field.press("Enter");
      await expect(page, address).toHaveURL(/[?&]q=/);
      await done();
      await expect(field).toHaveValue(text);
      await expectList(page, `${address} ${text}`);
    }
    await page
      .getByRole("button", { name: /^Clear/ })
      .first()
      .click({ timeout: 5000 });
    await expect(page, address).not.toHaveURL(/[?&]q=/);
    await done();
    await expect(field).toHaveValue("");
  }
  expect(refused).toEqual([]);
});

test("every long list goes to its next page and back", async ({ page }) => {
  await register(page);
  await fillUntidily(page);
  const asked: URL[] = [];
  // The lists are short here. The server says how long they are, so that is what is changed.
  await page.route(
    /\/api\/v1\/(cards|worth-selling|worth-buying|opportunities|graded-prices|alerts)(\?|$)/,
    async (route) => {
      asked.push(new URL(route.request().url()));
      const response = await route.fetch();
      await route.fulfill({ response, json: { ...(await response.json()), total: 1000 } });
    },
  );
  for (const address of Object.keys(lists).filter((one) =>
    /cards|worth-[sb]|opp|graded/.test(one),
  )) {
    await test.step(address, async () => {
      await page.goto(address);
      const offset = () => Number(asked.at(-1)?.searchParams.get("offset") ?? 0);
      const pager = page.getByRole("main").getByRole("navigation", { name: /^Page \d+ of \d+/ });
      await expect(pager.getByRole("button", { name: "Previous" })).toBeDisabled();
      await pager.getByRole("button", { name: "Next" }).click();
      await expect(pager).toContainText("Page 2 of");
      await expect(page).toHaveURL(/[?&]page=2/);
      await expect.poll(offset, address).toBeGreaterThan(0);
      await pager.getByRole("button", { name: "Previous" }).click();
      await expect(pager).toContainText("Page 1 of");
      await expect(page).not.toHaveURL(/[?&]page=/);
    });
  }
  await page.unrouteAll({ behavior: "wait" });
});
