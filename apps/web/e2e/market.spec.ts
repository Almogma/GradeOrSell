import { expect, test, type Page } from "@playwright/test";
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
const graded = {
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
};

const outcome = {
  chance: "0.2",
  rejected: "0.05",
  ten: "240",
  paid: "100",
  average: "-31",
  worst: "-88",
};

const captain = {
  printing,
  status: "experimental",
  confidence: "medium",
  closed: [],
  scores: {
    market_heat: "low",
    valuation_quality: "medium",
    liquidity: "medium",
    grading_economics: "medium",
    data_confidence: "high",
    manipulation_risk: "low",
    historical_evidence: "unknown",
  },
  warnings: [],
  price: "60",
  asked: "59",
  value: {
    amount: "110",
    low: "100",
    high: "118",
    basis: "near_mint",
    sales: 11,
    since: "2026-10-02",
    last_sold_on: "2026-12-28",
    confidence: "medium",
  },
  refusal: null,
  queried_on: "2026-12-30",
  source_changed_on: "2026-12-12",
  deal: { pay: "59", cost: "65", resale: "81", gap: "16", margin: "0.246", usual_gap: "24" },
  grading: {
    verdict: "depends",
    careful: outcome,
    usual: { ...outcome, chance: "0.3", average: "5" },
    hopeful: { ...outcome, chance: "0.4", ten: "300", average: "40" },
    sensitivity: [{ change: "ten_falls", average: "-12" }],
    needed: "0.28",
    limit: "0.5",
    is_own: false,
    sales: 9,
    url: "https://example.com/graded",
    status: "insufficient",
    closed: [{ gate: "confidence", reason: "few_sold" }],
  },
};

const models = [
  { engine: "valuation", version: 1, kind: "model", state: "experimental" },
  { engine: "undervalued", version: 1, kind: "hypothesis", state: "experimental" },
];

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
  graded,
};

// Which cards pass comes from outside prices, so the answers are made up here.
async function answer(page: Page, change: object, empty: object = {}) {
  await page.route("**/api/v1/market-intelligence?*", (route) => {
    const query = new URL(route.request().url()).searchParams;
    return route.fulfill({
      json: {
        is_on: true,
        is_paused: false,
        has_raw_sales: true,
        has_offers: false,
        currency: "USD",
        budget: query.get("budget"),
        cheapest: "15",
        records: [],
        ready: { offers: [], seen: 0, waiting: 0, seen_at: null },
        mode: query.get("mode"),
        models,
        markets: [
          {
            game: "one-piece",
            language: "en",
            pulse: { cards: 700, day: "0", week: "0.01", month: "-0.09", rising: "0.31" },
            priced_on: "2026-12-01",
            considered: 900,
            ranked: 700,
            left_out: { young: 50, price: 150 },
          },
        ],
        movers: [
          {
            state: "hype",
            cards: [{ printing, price: "60", day: "0", week: "0.2", month: "0.4", place: "99" }],
          },
          { state: "falling", cards: [] },
        ],
        characters: [
          {
            name: "Test Captain",
            game: "one-piece",
            language: "en",
            pulse: { cards: 12, day: "0", week: "0.01", month: "0.07", rising: "0.8" },
            sales: { quarter: 80, pace: "often", recent: 70, before: 50 },
          },
        ],
        ...change,
        ...(query.get("mode") === "validated" && empty),
      },
    });
  });
}

const nothing = {
  cards: [],
  cost: "0",
  left: "500",
  considered: 700,
  closed: { price: 650, confidence: 690 },
  reasons: { no_sales: 650, low_confidence: 40 },
  refused: {},
};

test("a budget buys what passed every check, or nothing", async ({ page }) => {
  await answer(
    page,
    {
      undervalued: [captain],
      grading: [captain],
      ready: { offers: [ready], seen: 12, waiting: 3, seen_at: "2026-12-30T20:00:00Z" },
      explorer: { ...nothing, cards: [captain], cost: "65", left: "435", refused: { set: 2 } },
      records: [{ ranked_on: "2026-11-01", method: 2, cards: 700, high: "0.05", all: "0.02" }],
    },
    { undervalued: [], grading: [], explorer: nothing },
  );
  await register(page);
  await page.goto("/market-intelligence");
  const main = page.getByRole("main");
  const explorer = main.getByRole("region", { name: "What the budget can buy" });
  await expect(explorer).toContainText("Kept$435.00");
  await expect(explorer).toContainText("They do not say that the price will rise.");
  await expect(explorer).toContainText("Same set2");
  await expect(explorer).toContainText("Experimental");
  const market = main.getByRole("region", { name: "Market overview" });
  await expect(market).toContainText(/That is \d+ days old\./);
  await market.getByText("700 of 900 cards looked at. Why not the others?").click();
  await expect(market).toContainText("50: the set is too new");

  const cheap = main.getByRole("region", { name: "Below what sales bring" });
  await expect(cheap).toContainText("low end of 11 sales");
  await expect(cheap).toContainText("asking price, condition not stated");
  const grading = main.getByRole("region", { name: "Buy raw, send to PSA" });
  await expect(grading).toContainText("Insufficient data");
  await expect(grading).toContainText("No advice: It sells too seldom, or nobody counted.");
  await expect(grading).toContainText("PSA gave 50%");
  const tens = main.getByRole("region", { name: "Ready PSA 10 below recent sales" });
  await expect(tens).toContainText("$118 (33%)");
  await expect(tens).toContainText("The newest sales are lower than those before.");
  await expect(tens.getByRole("link", { name: "Open at Test shop" })).toHaveAttribute(
    "href",
    "https://example.com/offer",
  );
  await expect(main.getByRole("region", { name: "Rising fast" })).toContainText("Test Captain");
  await expect(main.getByRole("region", { name: "Characters that rose" })).toContainText(
    "80 graded sales in 90 days",
  );
  await expect(main).toContainText("Nov 1, 2026");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Validated", exact: true }).click();
  await expect(page).toHaveURL(/mode=validated/);
  await expect(explorer).toContainText("Keep the money");
  await expect(explorer).toContainText("No calculation is confirmed by the independent reviewer");
  await expect(explorer).toContainText("No real sales are known.650");
  await expect(explorer.getByRole("link")).toHaveCount(0);

  // An amount of one's own, a usual one, and what is no amount.
  const budget = page.getByLabel("Budget, in USD");
  await budget.fill("137,50");
  await expect(page).toHaveURL(/budget=137\.5/);
  // Typed slowly, so that the page asks in between.
  await budget.fill("1,2");
  await expect(page).toHaveURL(/budget=1\.2(&|$)/);
  await budget.press("End");
  await budget.pressSequentially("00");
  await expect(page).toHaveURL(/budget=1200/);
  await budget.blur();
  await expect(budget).toHaveValue("1200");
  await budget.fill("0");
  await expect(main).toContainText("Enter an amount from 1");
  await page.getByRole("button", { name: "$1,000", exact: true }).click();
  await expect(page).toHaveURL(/budget=1000/);
  await expect(budget).toHaveValue("1000");
  await page.getByRole("slider", { name: "Budget slider" }).fill("0");
  await expect(page).toHaveURL(/budget=10(&|$)/);
  await expectAccessible(page);
});

test("withdrawn advice says so, and the rest of the page stays", async ({ page }) => {
  await answer(page, { is_paused: true, explorer: nothing, undervalued: [], grading: [] });
  await register(page);
  await page.goto("/market-intelligence");
  const main = page.getByRole("main");
  await expect(main.getByRole("region", { name: "What the budget can buy" })).toContainText(
    "Recommendations are withdrawn until they are repaired",
  );
  await expect(main).toContainText("Test Captain");
  for (const name of ["Below what sales bring", "Buy raw, send to PSA"])
    await expect(main.getByRole("region", { name })).toHaveCount(0);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("a card shows what every conclusion rests on", async ({ page }) => {
  const sale = {
    sold_on: "2026-12-28",
    price: "108",
    marketplace: "eBay",
    condition: "near_mint",
    title: "Test Captain Alternate Art",
    url: "https://example.com/sold",
    provider: "pokeinvest",
    retrieved_at: "2026-12-30T20:00:00Z",
    held_back: null,
    in_value: true,
  };
  await page.route(`**/api/v1/market-intelligence/cards/0`, (route) =>
    route.fulfill({
      json: {
        currency: "USD",
        is_paused: false,
        card: {
          ...captain,
          status: "suspicious",
          closed: [{ gate: "risk", reason: "jumped" }],
          warnings: ["jumped"],
        },
        sales: [sale],
        held_back: [{ ...sale, price: "12", condition: null, held_back: "worn", in_value: false }],
        history: [
          { at: "2026-01-01T20:00:00Z", value: "50" },
          { at: "2026-06-01T20:00:00Z", value: "60" },
        ],
        heat: { printing, price: "60", day: "0", week: "0.2", month: "0.4", place: "99" },
        rank: {
          score: "97.4",
          parts: { offers: 95, breadth: 80, character: 20, comparables: 50 },
          unknown: ["comparables"],
          ranked_on: "2026-12-30",
          method: 2,
        },
        models,
      },
    }),
  );
  await register(page);
  await page.goto("/market-intelligence/0");
  const main = page.getByRole("main");
  const checks = main.getByRole("region", { name: "The checks" });
  await expect(checks).toContainText("Suspicious");
  await expect(checks).toContainText("RiskThe price jumped lately.");
  await expect(checks).toContainText("IdentityPassed");
  const value = main.getByRole("region", { name: "Value from real sales" });
  await expect(value).toContainText("$110");
  await expect(value).toContainText("11 sales as near mint");
  await expect(value).toContainText("This price sinceDec 12, 2026");
  const used = main.getByRole("region", { name: "Real sales of a year" });
  await expect(used).toContainText("$108.00");
  await expect(used).toContainText("In the value");
  await expect(used.getByRole("link", { name: "Prices by PokeInvest" })).toBeVisible();
  await expect(main.getByRole("region", { name: "Sales left out" })).toContainText(
    "Condition not statedWorn or damaged",
  );
  await expect(main.getByRole("region", { name: "Signals of the past" })).toContainText(
    "Above 97% of the ranked cards of its market, Dec 30, 2026, method 2.",
  );
  await expect(main).toContainText("the price of a 10 falls by 40%");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

// The market of the test server is empty, so its answers are made up here.
test("wait for a price of any card", async ({ page }) => {
  const now = {
    amount: "310",
    is_sure: true,
    sales: 7,
    at: "2026-12-30T20:00:00Z",
    last_sold_on: "2026-12-28",
  };
  const items: object[] = [];
  const asked: object[] = [];
  await page.route("**/api/v1/watchlist", async (route) => {
    if (route.request().method() === "GET") {
      return route.fulfill({ json: { items, most: 100, currency: "USD" } });
    }
    const body = route.request().postDataJSON();
    asked.push(body);
    items.push({
      ...body,
      id: "w1",
      printing,
      currency: "USD",
      created_at: now.at,
      reached_at: null,
      now: null,
      is_unknown: true,
    });
    return route.fulfill({ status: 204 });
  });
  await page.route("**/api/v1/watchlist/cards?*", (route) =>
    route.fulfill({
      json: route.request().url().includes("captain")
        ? [
            {
              printing,
              raw: { ...now, amount: "60", sales: null, last_sold_on: null, is_sure: false },
              ten: now,
            },
          ]
        : [],
    }),
  );
  await page.route("**/api/v1/watchlist/w1", (route) => {
    items.length = 0;
    return route.fulfill({ status: 204 });
  });
  await register(page);
  await page.goto("/watchlist");
  const main = page.getByRole("main");
  await expect(main).toContainText("You wait for no price yet");
  const words = main.getByRole("searchbox", { name: "Find a card" });
  await words.fill("nobody");
  await main.getByRole("button", { name: "Search" }).click();
  await expect(main).toContainText("No card fits.");
  await words.fill("captain");
  await words.press("Enter");
  const results = main.getByRole("list", { name: "Cards that fit" });
  await expect(results).toContainText("$310.00By 7 sales. The newest on Dec 28, 2026.");
  await results.getByRole("button", { name: "Watch the price of Test Captain" }).click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Today $60.00. The market price. Not sure enough");
  await dialog.getByRole("button", { name: "PSA 10" }).click();
  await expect(dialog).toContainText("Today $310.00. By 7 sales.");
  await expectAccessible(page);
  // Who waits for what is there already hears so before, and not as news.
  await dialog.getByLabel("Price in USD").fill("320");
  await expect(dialog.getByRole("status")).toContainText("The price is there already");
  await dialog.getByLabel("Price in USD").fill("250");
  await expect(dialog.getByRole("status")).toBeHidden();
  await dialog.getByRole("button", { name: "Watch", exact: true }).click();
  await expect(dialog).toBeHidden();
  expect(asked).toEqual([{ product_id: "0", grade: "10", direction: "below", amount: "250" }]);
  await expect(main).toContainText("Waits until PSA 10 falls to $250.00");
  await expect(main).toContainText("does not have this card, so no alert will come");
  await expect(main).toContainText("1 of 100");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await main.getByRole("button", { name: "Stop watching Test Captain, PSA 10" }).click();
  await expect(main).toContainText("You wait for no price yet");
});

// No round of the test server is old enough, so its answers are made up here.
test("see what became of shadow portfolios", async ({ page }) => {
  const month = {
    days: 30,
    portfolios: 5,
    periods: 1,
    is_enough: false,
    net: "-0.21",
    marked: "0.08",
    ahead: "0.04",
    positive: "0.2",
    lowest: "-0.4",
    highest: "0.02",
    used: "0.93",
    fees: "0.15",
    bought: 40,
    missed: 3,
    unpriced: 1,
    lost: "0.9",
  };
  const record = {
    strategy: "long_term",
    version: 1,
    is_replay: false,
    is_in_use: true,
    is_graded: false,
    has_gates: false,
    holds: 365,
    rounds: 5,
    cards: 43,
    spent: "0.95",
    performances: [month],
    drawdown: "0.4",
    alike: "0.3",
    sold: null,
  };
  await page.route("**/api/v1/market-intelligence/shadow?*", (route) =>
    route.fulfill({
      json: {
        is_on: true,
        rounds: 5,
        started_on: "2026-11-20",
        last_on: "2026-12-26",
        next_on: "2027-01-02",
        considered: 2100,
        closed: { price: 2100, confidence: 2100 },
        budgets: [20, 500],
        budget: Number(new URL(route.request().url()).searchParams.get("budget")),
        strategy: "long_term",
        high: 80,
        horizons: [
          { days: 30, rounds: 5, missed: 0, first_on: null },
          { days: 90, rounds: 0, missed: 0, first_on: "2027-02-18" },
        ],
        records: [
          record,
          { ...record, strategy: "undervalued", has_gates: true, cards: 0, performances: [] },
          { ...record, version: 2, is_replay: true },
        ],
        bought_on: "2026-12-19",
        shown_after: 7,
        purchases: [
          {
            id: "00000000-0000-4000-8000-000000000001",
            name: "Test Captain",
            number: "OP01-001",
            set_name: "Test Set",
            rarity: "Leader",
            finish: "Foil",
            url: "https://example.com/card",
            market_price: "60",
            low: "40",
            pay: "60",
            cost: "65",
            priced_at: "2026-12-19T20:00:00Z",
            confidence: "low",
            is_eligible: false,
            sold: null,
            heat: 71.5,
            margin: null,
            grading_rate: "-0.2",
            score: 98.7,
            outcome: "dearer",
            paid: null,
          },
        ],
      },
    }),
  );
  await register(page);
  await page.goto("/market-intelligence/shadow");
  const main = page.getByRole("main");
  await expect(main).toContainText("Nothing was ordered or paid.");
  await expect(main).toContainText("Stopped by a check: Price 2,100, Confidence 2,100");
  const laboratory = main.getByRole("region", { name: "How the strategies did" });
  await expect(
    laboratory.getByRole("listitem").filter({ hasText: "Chosen afterwards" }),
  ).toContainText("After all costs-21%");
  await expect(laboratory).toContainText("Only one period so far. Too few");
  await expect(laboratory).toContainText("No card passed, so the money was kept.");
  await expect(laboratory).toContainText("Chosen afterwards");
  await laboratory.getByRole("button", { name: "90 days" }).click();
  await expect(laboratory).toContainText("The first numbers come on Feb 18, 2027.");
  await expect(laboratory).not.toContainText("After all costs");
  await laboratory.getByRole("combobox", { name: "Budget" }).selectOption("20");
  await expect(page).toHaveURL(/budget=20&days=90/);
  const chosen = main.getByRole("region", { name: "What was chosen" });
  await expect(chosen).toContainText("Too dear");
  await expect(chosen).toContainText("Past signals 98 of 100");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

// Nothing is wrong on the test server, so its answers are made up here.
test("see whether the market data can be trusted", async ({ page }) => {
  const job = {
    worker: "prices",
    state: "good",
    last_run: "2026-12-31T05:00:00Z",
    last_success: "2026-12-31T05:00:00Z",
    late_after_hours: 48,
    failures: 0,
  };
  await page.route("**/api/v1/market-intelligence/health", (route) =>
    route.fulfill({
      json: {
        checked_at: "2026-12-31T09:00:00Z",
        is_paused: true,
        markets: [
          {
            game: "one-piece",
            language: "en",
            priced_on: "2026-12-31",
            moved: "0.41",
            ranked_on: "2026-12-31",
            considered: 900,
            ranked: 520,
            left_out: { stale: 12 },
            kept: "0.12",
            compared_on: "2026-12-30",
            is_unusual: true,
          },
        ],
        trust: {
          cards: 520,
          confidence: { low: 500, medium: 20 },
          closed: { risk: 520, price: 480 },
          statuses: { suspicious: 520 },
          suspicious: [
            {
              reason: "unusual_ranking",
              printing: {
                id: "00000000-0000-4000-8000-000000000001",
                name: "Nami",
                number: "OP01-016",
                version: "Parallel",
                set_name: "Romance Dawn",
                game: "one-piece",
                language: "en",
                rarity: "R",
                finish: "Foil",
                url: "https://www.tcgplayer.com/product/1",
                picture_url: null,
                large_picture_url: null,
              },
            },
          ],
          held_back: { worn: 14 },
        },
        research: [{ engine: "heat", version: 1, kind: "observation", state: "experimental" }],
        workers: {
          jobs: [job, { ...job, worker: "shadow", state: "failing", failures: 3 }],
          queue: 640,
          is_queue_long: true,
          usage: [{ source: "PokeInvest", used: 10, allowed: 10, is_waiting: true }],
          checks: [{ check: "counts_differ", count: 1 }],
        },
      },
    }),
  );
  await register(page);
  await page.goto("/market-intelligence/health");
  const main = page.getByRole("main");
  const markets = main.getByRole("region", { name: "Prices and rankings" });
  await expect(markets).toContainText("This ranking changed more than any did in the past.");
  await expect(markets).toContainText("520of 900 looked at");
  await expect(main).toContainText("The whole ranking of its market changed too much at once.");
  const services = main.getByRole("region", { name: "Services" });
  await expect(services.getByRole("listitem").filter({ hasText: "Shadow" })).toContainText("Fails");
  await expect(services).toContainText("3 failures this week");
  await expect(services).toContainText("10 of 10");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});
