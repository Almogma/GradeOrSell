import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, failOnPageErrors, register } from "./helpers";

failOnPageErrors(test);

const printing = {
  id: "0",
  name: "Test Captain",
  version: "Alternate Art",
  number: "T9-001",
  set_name: "Test set",
  game: "one-piece",
  language: "en",
  rarity: "SEC",
  finish: "Foil",
  picture_url: "",
  large_picture_url: "",
  url: "https://example.com/card",
};
const captain = {
  printing,
  score: "97.4",
  parts: { offers: 95, breadth: 80, character: 20, comparables: 50 },
  unknown: ["comparables"],
  character: "test captain",
  others: 12,
  character_change: "-0.11",
  comparable: null,
  peers: 1,
  price: "60",
  lowest_offer: "59",
  week_change: "0",
  month_change: "-0.08",
  pay: "60",
  cost: "65",
  change: { low: "-0.2", middle: "0.4", high: "1.5" },
  net: { low: "-23.36", middle: "7.87", high: "65" },
  owned: 0,
  graded: {
    ten: "300",
    sales: 9,
    caution: null,
    if_ten: "120",
    if_nine: "-40",
    if_lower: "-80",
    average: "-10",
    average_rate: "-0.05",
    paid: "130",
    chance: "0.3",
    needed: "0.35",
    ten_dollars: "300",
    most_ready: "215",
    most_ready_dollars: "215",
    own_ten: "290",
    url: "https://example.com/graded",
  },
  sales: { quarter: 0, pace: "hardly", recent: 1, before: 4 },
  following: {
    name: "Test Captain",
    game: "one-piece",
    cards: 6,
    sales: { quarter: 80, pace: "often", recent: 70, before: 50 },
    change: "0.25",
  },
  history: [
    { at: "2026-01-01T20:00:00Z", value: "50" },
    { at: "2026-06-01T20:00:00Z", value: "60" },
  ],
};

const ready = {
  printing,
  title: "2025 Test Captain Alternate Art #001 PSA 10",
  marketplace: "Test shop",
  url: "https://example.com/offer",
  checked_at: "2026-12-30T20:00:00Z",
  price: "200",
  paid: "241.9",
  saved: "118",
  saving: "0.33",
  if_resold: "17.65",
  warnings: ["falling"],
  owned: 0,
  raw: "60",
  graded: captain.graded,
};

// Which cards stand high comes from outside prices, so the answers are made up here.
test("a budget buys cards, or stays", async ({ page }) => {
  await page.route("**/api/v1/market-intelligence?*", async (route) => {
    const answer = await (await route.fetch()).json();
    const query = new URL(route.request().url()).searchParams;
    const cards = query.get("weeks") === "52" ? [captain] : [];
    await route.fulfill({
      json: {
        ...answer,
        is_on: true,
        ranked_on: "2026-12-30",
        markets: [
          { game: "one-piece", language: "en", ranked: 700, week: "0", month: "-0.09", worth: 40 },
        ],
        basket: {
          ids: cards.map((card) => card.printing.id),
          cost: cards.length ? "65" : "0",
          left: String(Number(query.get("budget")) - (cards.length ? 65 : 0)),
          net: cards.length ? captain.net : { low: "0", middle: "0", high: "0" },
        },
        chosen: cards,
        opportunities: cards,
        characters: [captain.following],
        counted: 240,
        fitting: cards.length,
        ready: {
          offers: cards.map(() => ready),
          seen: 12,
          waiting: 3,
          seen_at: "2026-12-30T20:00:00Z",
        },
        month: [{ printing, price: "60", change: "0.4", score: "97" }],
        records: [{ ranked_on: "2026-11-01", cards: 700, high: "0.05", all: "0.02" }],
      },
    });
  });
  await register(page);
  await page.goto("/market-intelligence");
  const main = page.getByRole("main");
  const basket = main.getByRole("region", { name: "What the budget buys" });
  await expect(basket).toContainText("Kept$435.00");
  await expect(main).toContainText("Nov 1, 2026");

  await basket.getByRole("button", { name: "Why Test Captain" }).click();
  await expect(basket).toContainText("the cheapest offer is $59.00");
  await expect(basket).toContainText("Other cards of the character did worse than most.");
  await expect(basket).toContainText("Not known, and counted as average: Price against its like.");
  await expect(basket).toContainText("Keep it raw: grading loses on average");
  await expect(basket).toContainText("costs about $290.00 for that 10");
  await expect(basket).toContainText("pays again up to $215.00");
  const tens = main.getByRole("region", { name: "Ready PSA 10 below recent sales" });
  await expect(tens).toContainText("$118.00 (33%)");
  await expect(tens).toContainText("The newest sales are lower than those before.");
  await expect(tens).toContainText("a cheap copy can get cheaper");
  await expect(tens.getByRole("link", { name: "Open at Test shop" })).toHaveAttribute(
    "href",
    "https://example.com/offer",
  );
  await expect(basket).toContainText("No graded copy of it sold in 90 days.");
  await expect(basket).toContainText("1 sale in the last three whole months, 4 in the three");
  await expect(basket).toContainText("80 graded copies of 6 known cards");
  await expect(main.getByRole("region", { name: /^Whose graded cards/ })).toContainText("80 sales");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // An amount of one's own, a usual one, and what is no amount.
  const budget = page.getByLabel("Budget, in USD");
  await budget.fill("137,50");
  await expect(page).toHaveURL(/budget=137\.5/);
  await expect(basket).toContainText("Kept$72.50");
  await budget.fill("0");
  await expect(main).toContainText("Enter an amount from 1");
  await page.getByRole("button", { name: "$1,000", exact: true }).click();
  await expect(basket).toContainText("Kept$935.00");
  await expect(budget).toHaveValue("1000");
  await page.getByRole("slider", { name: "Budget slider" }).fill("0");
  await expect(page).toHaveURL(/budget=10(&|$)/);

  await page.getByRole("button", { name: "3 months" }).click();
  await expect(basket).toContainText("Keep the money");
  await expect(tens).toContainText("None now within this budget. 12 offers were compared.");
  await expect(main.getByRole("region", { name: /^Best opportunities/ })).toHaveCount(0);
  await expectAccessible(page);
});
