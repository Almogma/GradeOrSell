import { expect, test, type Page } from "@playwright/test";
import type { components } from "@/lib/api/schema";
import { expectAccessible, expectNoSidewaysScroll, failOnPageErrors, register } from "./helpers";
import { fillUntidily, send } from "./untidy-collection";

failOnPageErrors(test);
test.describe.configure({ mode: "parallel" });

type Schemas = components["schemas"];

async function openFilters(page: Page) {
  const filters = page.getByRole("main").getByRole("button", { name: /^Filters/ });
  if (await filters.isVisible()) await filters.click();
}

test("read a chart with the keyboard and with a finger", async ({ page }) => {
  await register(page);
  const { main } = await fillUntidily(page);
  await page.goto(`/cards/${main}`);
  const market = page.getByRole("region", { name: "Market" });
  await market.getByRole("button", { name: "Graded" }).click();
  const chart = market.getByRole("img", { name: /^Sales of PSA 10 and PSA 9/ });
  const reading = market.locator("[aria-live=polite]");
  await chart.focus();
  await chart.press("ArrowLeft");
  await expect(reading).toContainText(/PSA (9|10) \$/);
  const last = await reading.innerText();
  await chart.press("ArrowLeft");
  await expect(reading).not.toHaveText(last);
  await chart.press("ArrowRight");
  await expect(reading).toHaveText(last);
  await chart.press("Escape");
  await expect(reading).not.toContainText("$");
  await chart.hover({ position: { x: 60, y: 60 } });
  await expect(reading).toContainText(/PSA (9|10) \$/);
});

test("fill in purchase prices of a long list", async ({ page }) => {
  test.setTimeout(60_000);
  await register(page);
  await page.goto("/import");
  await page.getByLabel("Choose a file").setInputFiles({
    name: "many.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      [
        "Portfolio Name,Category,Set,Product Name,Card Number,Quantity",
        ...Array.from({ length: 130 }, (_, n) => `Main,One Piece,Test,Card ${n},T9-${1000 + n},1`),
      ].join("\n"),
    ),
  });
  await page.getByRole("button", { name: "Add 130 items" }).click();
  await expect(page.getByText("130 items were added")).toBeVisible();

  await page.goto("/purchase-prices");
  const main = page.getByRole("main");
  await main.getByRole("button", { name: /^Next \d+/ }).click();
  await expect(page).toHaveURL(/from=/);
  await main.getByRole("button", { name: "Previous" }).click();
  await expect(page).not.toHaveURL(/from=/);
  await page.goto("/purchase-prices?from=5000");
  await main.getByRole("button", { name: "Back to the start" }).click();
  await main.getByLabel("Select this page").check();
  await main.getByRole("button", { name: "Select everything in this list" }).click();
  await expect(main.getByText("130 selected")).toBeVisible();
  await expectNoSidewaysScroll(page);
  // None of them has a value, so the total can only be divided equally.
  await page.getByRole("button", { name: "Bought together" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Total paid").fill("1300");
  await dialog.getByLabel("Currency").selectOption("EUR");
  await expect(dialog.getByText("no known value, so the total cannot be divided")).toBeVisible();
  await dialog.getByRole("button", { name: "Divide equally" }).click();
  await expect(dialog.getByText(/Each gets/)).toContainText("€10.00");
  await dialog.getByRole("button", { name: "Save for 130 items" }).click();
  await expect(main.getByText("Every item has a purchase price.")).toBeVisible();
});

test("limit the recommendations, and stop comparing", async ({ page }) => {
  await register(page);
  await fillUntidily(page);
  await page.goto("/opportunities");
  const main = page.getByRole("main");
  const rows = main.getByRole("row", { name: /T1-/ });
  await expect(rows.first()).toBeVisible();
  const before = await rows.count();
  const boxes = main.getByRole("checkbox", { name: /^Compare / });
  await boxes.first().check();
  await expect(main.getByText("1 of at most")).toBeVisible();
  await main.getByRole("button", { name: "Clear", exact: true }).click();
  await expect(boxes.first()).not.toBeChecked();
  await openFilters(page);
  await main.getByRole("button", { name: "More limits" }).click();
  const dialog = page.getByRole("dialog", { name: "More limits" });
  await dialog.getByLabel("Expected gain, at least").fill("1000000");
  await dialog.getByRole("button", { name: "Apply" }).click();
  await expect(page).toHaveURL(/min_gain=1000000/);
  await expect(rows).toHaveCount(0);
  await main
    .getByRole("button", { name: /^Clear/ })
    .first()
    .click();
  await expect(rows).toHaveCount(before);
});

test("change the assumptions of the calculator", async ({ page }) => {
  await register(page);
  const { main: id } = await fillUntidily(page);
  await page.goto(`/cards/${id}`);
  const panel = page.getByRole("region", { name: "Grading calculator" });
  const chances = panel.getByLabel(/^Chance of/);
  await expect(chances.first()).toBeVisible();
  const before = await chances.count();
  await panel.getByRole("button", { name: "Add a lower grade" }).click();
  await expect(chances).toHaveCount(before + 1);
  await panel.getByLabel("Chance of PSA 10, %").fill("60");
  await panel.getByLabel("Chance of PSA 9, %").fill("40");
  await expect(panel.getByText(/brings more on average than selling RAW/)).toBeVisible();
  await panel.getByLabel("Currency", { exact: true }).selectOption("ILS");
  await panel.getByLabel("Grading company").selectOption("BGS");
  await expect(panel.getByLabel("Chance of BGS 10, %")).toBeVisible();
  await expect(panel.getByRole("alert")).toHaveCount(0);
  await expectNoSidewaysScroll(page);
});

test("copy an offer for eBay", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await register(page);
  const { main: id, doubtful } = await fillUntidily(page);
  await page.goto(`/cards/${id}`);
  const open = page.getByRole("button", { name: /^Prepare listing/ }).filter({ visible: true });
  await open.click();
  const offer = page.getByRole("dialog", { name: "eBay listing" });
  await offer.getByRole("button", { name: "Copy Title" }).click();
  await expect(offer.getByText("Copied")).toBeVisible();
  const title = await page.evaluate(() => navigator.clipboard.readText());
  expect(title).toContain("Luffy");
  expect(title.length).toBeLessThanOrEqual(80);
  await context.clearPermissions();
  // A name that buyers abroad cannot read is no reason to fail.
  await page.goto(`/cards/${doubtful}`);
  await open.click();
  await expect(offer.getByRole("button", { name: "Copy Description" })).toBeVisible();
  await expect(offer.getByRole("alert")).toHaveCount(0);
});

test("add a sealed product and a graded card by hand", async ({ page }) => {
  await register(page);
  await send(page, "POST", "/collections", { name: "Main" });
  await page.goto("/cards/new");
  const main = page.getByRole("main");
  await main.getByLabel("Franchise").selectOption("pokemon");
  await main.getByLabel("Kind", { exact: true }).selectOption("sealed");
  await expect(main.getByLabel("Condition")).toHaveCount(0);
  await expect(main.getByLabel("Grading company")).toHaveCount(0);
  await main.getByLabel("Name", { exact: true }).fill("Test Box");
  await main.getByLabel("Set name").fill("Test Set");
  await main.getByRole("button", { name: "Add card" }).click();
  await page.waitForURL(/\/cards(\?|$)/);
  await expect(main.getByRole("link", { name: /Test Box/ })).toBeVisible();

  await page.goto("/cards/new");
  await main.getByLabel("Name", { exact: true }).fill("Test Slab");
  await main.getByLabel("Card number").fill("T1-001");
  await main.getByLabel("Set code").fill("T1");
  await main.getByLabel("Grading company").selectOption("PSA");
  await expect(main.getByLabel("Condition")).toHaveCount(0);
  await main.getByLabel("Grade", { exact: true }).selectOption("9");
  await main.getByRole("button", { name: "Add card" }).click();
  await expect(main.getByRole("link", { name: /Test Slab/ })).toBeVisible();
  await expect(main.getByText("PSA 9").filter({ visible: true }).first()).toBeVisible();
});

test("search and sort out the checklist of a set", async ({ page }) => {
  await register(page);
  const card = (number: string, name: string, rarity: string) => ({
    number,
    name,
    rarity,
    traits: {},
    copies: 0,
    card_id: null,
    printings: [],
  });
  await page.route("**/api/v1/checklists/set?*", (route) =>
    route.fulfill({
      json: {
        name: "Test Set",
        code: "T1",
        language: "en",
        released_on: null,
        cards: [card("T1-001", "Pirate", "SEC"), card("T1-002", "Sailor", "C")],
      },
    }),
  );
  await page.goto("/games/one-piece/set?language=en&name=Test+Set");
  const main = page.getByRole("main");
  await expect(main.getByText("Pirate")).toBeVisible();
  await main.getByRole("searchbox").fill("sail 002");
  await main.getByRole("searchbox").press("Enter");
  await expect(main.getByText("Pirate")).toBeHidden();
  await expect(main.getByText("Sailor").first()).toBeVisible();
  await main.getByRole("button", { name: "Clear", exact: true }).click();
  await openFilters(page);
  await main.getByLabel("Rarity").selectOption("SEC");
  await expect(main.getByText("Sailor")).toBeHidden();
  await expect(main.getByText("Pirate")).toBeVisible();
});

test("choose between the entries of several cards at once", async ({ page }) => {
  await register(page);
  const { main: id } = await fillUntidily(page);
  const card = await send<Schemas["CardOut"]>(page, "GET", `/cards/${id}`);
  const entry = (
    external_id: string,
    variety: string,
    print: Schemas["EntryOut"]["print"],
  ): Schemas["EntryOut"] => ({
    external_id,
    title: "Test",
    set_name: "Set",
    number: "001",
    variety,
    sales: 1,
    url: `https://example.com/${external_id}`,
    graded: 40,
    ten_value: "1100.00",
    print,
  });
  const result: Schemas["CollectedOut"] = {
    source: "Example",
    status: "review",
    doubt: "",
    entry: null,
    candidates: [
      entry("a", "Alternate Art", "first"),
      entry("b", "Alternate Art-Errata", "corrected"),
    ],
    checked_at: null,
  };
  await page.route(/\/api\/v1\/graded-sales\?/, (route) =>
    route.fulfill({
      json: {
        is_on: true,
        source: "Example",
        progress: { found: 10, review: 25, unknown: 3, printings: 1200 },
        waiting: [{ card, result }],
      } satisfies Schemas["GradedSales"],
    }),
  );
  await page.goto("/graded-sales");
  const main = page.getByRole("main");
  await expect(main.getByText("38 of 1,200 cards checked, 10 found.")).toBeVisible();
  const first = main.getByRole("button", { name: /First print · Alternate Art/ });
  await expect(first).toContainText("PSA 10 about $1,100.00");
  await expect(first).toContainText("40 copies graded");
  await expect(main.getByRole("button", { name: /Corrected print/ })).toBeVisible();
  await expect(main).toContainText("This card was printed twice.");
  await expectAccessible(page);
  await main.getByRole("button", { name: "Next" }).click();
  await expect(main.getByText(/Page 2 of/).last()).toBeVisible();

  // One press is enough.
  let chosen: unknown;
  await page.route(/\/api\/v1\/cards\/[^/]+\/graded-sales$/, (route) => {
    chosen = route.request().postDataJSON();
    return route.fulfill({ json: { is_on: true, result } satisfies Schemas["Collected"] });
  });
  await first.click();
  await expect(main.getByText("Saved: First print · Alternate Art.")).toBeVisible();
  expect(chosen).toEqual({ external_id: "a" });
  await main.getByRole("button", { name: "Change", exact: true }).click();
  await main.getByRole("button", { name: "None of these" }).click();
  await expect(main.getByText("Saved: None of these.")).toBeVisible();
  expect(chosen).toEqual({ external_id: null });
  await expect(main.getByRole("button", { name: "Show the next cards" })).toBeVisible();
  await page.goto("/graded-prices");
  await expect(main.getByRole("link", { name: /25 cards have several versions/ })).toBeVisible();
});

test("drop a file, and make the menu narrow", async ({ page, isMobile }) => {
  test.skip(isMobile, "A phone has neither.");
  await register(page);
  await page.goto("/import");
  const data = await page.evaluateHandle(() => {
    const files = new DataTransfer();
    files.items.add(new File(["Name,Number,Set\nDropped,T1-001,Test"], "dropped.csv"));
    return files;
  });
  await page.getByRole("main").getByText("Choose a file").dispatchEvent("drop", {
    dataTransfer: data,
  });
  await page.waitForURL(/\/import\/[\da-f-]{36}/);
  await expect(page.getByText("Dropped").first()).toBeVisible();

  const shell = page.locator("[data-sidebar]");
  const before = await shell.getAttribute("data-sidebar");
  await page.getByRole("button", { name: "Show or hide the page names" }).click();
  await expect(shell).not.toHaveAttribute("data-sidebar", before!);
  const after = await shell.getAttribute("data-sidebar");
  await page.reload();
  await expect(shell).toHaveAttribute("data-sidebar", after!);
});
