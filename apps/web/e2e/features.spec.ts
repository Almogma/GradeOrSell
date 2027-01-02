import { createHash } from "node:crypto";
import { expect, test, type Page, type Route } from "@playwright/test";
import type { components } from "@/lib/api/schema";
import {
  expectAccessible,
  expectNoSidewaysScroll,
  failOnPageErrors,
  password,
  register,
} from "./helpers";
import { fillUntidily, send, startImport } from "./untidy-collection";

failOnPageErrors(test);
test.describe.configure({ mode: "parallel" });

type Schemas = components["schemas"];
type Method = "GET" | "POST" | "PUT" | "DELETE";

/**
 * Answers in place of the server, where the real answer needs a key, an outside source or days of
 * waiting. The types are those of the API, so an answer that it cannot give does not compile.
 * What the server itself does with each source is tested in apps/api/tests.
 */
async function answer(
  page: Page,
  path: string,
  give: Partial<Record<Method, (route: Route) => object | null>>,
) {
  await page.route(`**/api/v1${path}`, async (route) => {
    const make = give[route.request().method() as Method];
    if (!make) return route.fallback();
    const json = make(route);
    await (json === null ? route.fulfill({ status: 204 }) : route.fulfill({ json }));
  });
}

const refuse = (page: Page, path: string, code: string, status = 400) =>
  page.route(`**/api/v1${path}`, (route) =>
    route.fulfill({ status, json: { error: { code, message: "" } } }),
  );

const hashOf = (text: string) => createHash("sha256").update(text).digest("hex");
const now = new Date().toISOString();
const yesterday = new Date(Date.now() - 86_400_000).toISOString();

async function filled(page: Page) {
  await register(page);
  const ids = await fillUntidily(page);
  const card = await send<Schemas["CardOut"]>(page, "GET", `/cards/${ids.main}`);
  return { ids, card };
}

test("find a card or a page from anywhere", async ({ page }) => {
  const { ids } = await filled(page);
  await page.goto("/settings");
  const dialog = page.getByRole("dialog", { name: "Search cards and pages" });
  const field = dialog.getByRole("combobox");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(async () => {
    await page.keyboard.press("Control+k");
    await expect(dialog).toBeVisible({ timeout: 500 });
  }).toPass();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  // The same key while the keyboard writes Hebrew.
  await page.evaluate(() => {
    const press = { key: "ל", code: "KeyK", ctrlKey: true, bubbles: true };
    document.body.dispatchEvent(new KeyboardEvent("keydown", press));
  });
  await expect(dialog).toBeVisible();
  // In Hebrew too, and on to the card with the keyboard alone.
  await field.fill("נאמי");
  await expect(dialog.getByRole("option")).toHaveCount(1);
  await expectAccessible(page);
  await field.press("Enter");
  await expect(page).toHaveURL(`/cards/${ids.doubtful}`);
  await expect(dialog).toBeHidden();

  await page.getByRole("banner").getByRole("button", { name: "Search cards" }).click();
  await field.fill("no such thing");
  await expect(dialog).toContainText("Nothing matches “no such thing”.");
  await field.fill("worth");
  await expect(dialog).toContainText("Nothing matches");
  await field.fill("test c");
  const options = dialog.getByRole("option");
  await expect(options.first()).toHaveAttribute("aria-selected", "true");
  await field.press("ArrowDown");
  await expect(options.first()).toHaveAttribute("aria-selected", "false");
  await field.press("ArrowUp");
  await expect(options.first()).toHaveAttribute("aria-selected", "true");
  await field.fill("sold");
  await dialog.getByRole("option", { name: "Sold", exact: true }).click();
  await expect(page).toHaveURL("/sold");

  // A slash opens it as well, but not while somebody writes one.
  await expect(page.getByRole("heading", { name: "Sold", exact: true, level: 1 })).toBeVisible();
  await page.keyboard.press("/");
  await field.fill("a/b");
  await expect(field).toHaveValue("a/b");
  await field.fill("one piece card game that is not there");
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();

  // More than fit are one step away.
  await page.route("**/api/v1/cards?q=*", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), total: 1234 } });
  });
  await page.getByRole("banner").getByRole("button", { name: "Search cards" }).click();
  await field.fill("test");
  await dialog.getByRole("option", { name: "Show all 1,234 cards" }).click();
  await expect(page).toHaveURL("/cards?q=test");
  await page.unrouteAll({ behavior: "wait" });
});

test("read the daily summary", async ({ page }) => {
  const { ids, card } = await filled(page);
  const move = { card, copies: 2, before: "90.1234", amount: "120.5", fraction: "0.3371" };
  const summary: Schemas["SummaryOut"] = {
    day: now.slice(0, 10),
    created_at: now,
    since: yesterday,
    prices_from: yesterday,
    moves: {
      currency: "USD",
      change: "-12.3456",
      up: [move],
      down: [{ ...move, before: "120.5", amount: "0", fraction: "-1" }],
      doubtful: [{ ...move, fraction: "25" }],
      doubtful_count: 7,
    },
    grading: {
      currency: "USD",
      count: 4,
      new: 1,
      items: [{ card, amount: "300.25", grade: "PSA 10" }],
    },
    selling: { currency: "USD", count: 3, new: null, items: [{ card, amount: "88", grade: null }] },
    updates: [
      { kind: "price", count: 12 },
      { kind: "advice", count: 3 },
    ],
  };
  await answer(page, "/daily-summary", { GET: () => summary });
  await page.goto("/daily-summary");
  const main = page.getByRole("main");
  await expect(main).toContainText("The price sources have sent nothing new since");
  await expect(main).toContainText("-$12.35");
  await expect(main).toContainText("was $90.12");
  await expect(main).toContainText("1 new");
  await expect(main).toContainText("the first summary");
  await expect(main).toContainText("at PSA 10, against selling RAW");
  await expect(main).toContainText("7 prices that jumped");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await main.getByRole("link", { name: /Luffy/ }).first().click();
  await expect(page).toHaveURL(`/cards/${ids.main}`);

  await page.goto("/daily-summary");
  await main.getByRole("link", { name: "Prices 12" }).click();
  await expect(main.getByRole("button", { name: "Updates" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(main.getByLabel("Type")).toHaveValue("price");

  // A quiet day still says what it is.
  summary.moves = { ...summary.moves, change: "0", up: [], down: [], doubtful: [] };
  summary.grading = { ...summary.grading, count: 0, new: 0, items: [] };
  await page.goto("/daily-summary");
  await expect(main.getByText("No clear move.")).toHaveCount(2);
  await expect(main.getByText("Nothing today.")).toHaveCount(1);
  await page.getByRole("button", { name: "Choose the hour" }).click();
  await expect(page.getByLabel("Hour of the daily summary")).toBeVisible();
});

test("read every kind of notification", async ({ page }) => {
  const { ids, card } = await filled(page);
  const nothing = {
    created_at: now,
    is_read: false,
    card: null,
    price: null,
    graded: null,
    gain: null,
    advice: null,
    source: null,
    server: null,
    target: null,
    buy: null,
    watch: null,
    health: null,
  };
  const currency = "USD" as const;
  const rise = { before: "10.1234", amount: "15", currency, fraction: "0.4817" };
  const fall = { ...rise, fraction: "-0.25" };
  const watch = {
    product_id: "00000000-0000-4000-8000-0000000000b2",
    name: "Zoro",
    number: "OP01-025",
    version: "",
    set_name: "Romance Dawn",
    language: "en",
    target: "300",
    amount: "290",
    currency,
  };
  const kinds: [string, Partial<Schemas["AlertOut"]> & Pick<Schemas["AlertOut"], "kind">][] = [
    ["The RAW price rose 48%, from $10.12 to $15.00.", { kind: "price", card, price: rise }],
    ["The RAW price fell 25%", { kind: "price", card, price: fall }],
    ["The value at the top grade rose 48%", { kind: "graded", card, graded: rise }],
    ["The value at the top grade fell 25%", { kind: "graded", card, graded: fall }],
    ["Grading is expected to bring more", { kind: "gain", card, gain: rise }],
    [
      "The recommendation changed from “Monitor the price” to “Sell RAW”.",
      { kind: "advice", card, advice: { before: "monitor", now: "sell_raw" } },
    ],
    [
      "The RAW price reached your target of $20.00. It is now $21.50.",
      {
        kind: "target",
        card,
        target: { direction: "above", target: "20", amount: "21.5", currency },
      },
    ],
    [
      "The RAW price fell to your target of $20.00.",
      {
        kind: "target",
        card,
        target: { direction: "below", target: "20", amount: "19", currency },
      },
    ],
    [
      "fell from $60.00 to $41.50, your price to buy. Pay $48.20 at most. With a PSA 10: +74%. On average over all grades: -12%.",
      {
        kind: "buy",
        buy: {
          product_id: "00000000-0000-4000-8000-0000000000b1",
          name: "Nami",
          number: "OP01-016",
          version: "Parallel",
          set_name: "Romance Dawn",
          language: "ja",
          before: "60",
          amount: "41.5",
          most: "48.2",
          currency,
          gain: "0.7412",
          average: "-0.12",
          wanted: "0.5",
        },
      },
    ],
    [
      "PSA 10 fell to the price you wait for, $300.00. It is now $290.00. By 6 recent sales.",
      { kind: "watch", watch: { ...watch, grade: "10", direction: "below", sales: 6 } },
    ],
    [
      "RAW rose to the price you wait for, $300.00. It is now $290.00.",
      { kind: "watch", watch: { ...watch, grade: "raw", direction: "above", sales: null } },
    ],
    [
      "TCGCSV has sent no prices since",
      { kind: "source", source: { provider: "tcgcsv", last_seen: yesterday } },
    ],
    [
      "The server has made no backup since",
      { kind: "server", server: { copy_kind: "here", last: yesterday } },
    ],
    [
      "The server has not made a backup yet.",
      { kind: "server", server: { copy_kind: "here", last: null } },
    ],
    [
      "The encrypted copy of the backups elsewhere has not worked since",
      { kind: "server", server: { copy_kind: "elsewhere", last: yesterday } },
    ],
    [
      "The encrypted copy of the backups elsewhere has not worked yet.",
      { kind: "server", server: { copy_kind: "elsewhere", last: null } },
    ],
    [
      "The ranking of One Piece Card Game (English) changed on Dec 30, 2026 more than any did",
      {
        kind: "health",
        health: { problem: "unusual_ranking", subject: "one-piece en", since: "2026-12-30" },
      },
    ],
    [
      "Work of the server has not succeeded since Dec 27, 2026: Shadow portfolios.",
      { kind: "health", health: { problem: "job", subject: "shadow", since: "2026-12-27" } },
    ],
    [
      "The market data contradicts itself: Ranked cards without a ranking.",
      {
        kind: "health",
        health: {
          problem: "discrepancy",
          subject: "ranked_without_ranking",
          since: "2026-12-28",
        },
      },
    ],
    [
      "Much work waits on the server and is not getting done.",
      { kind: "health", health: { problem: "queue", subject: "", since: "2026-12-28" } },
    ],
  ];
  const items: Schemas["AlertOut"][] = kinds.map(([, alert], index) => ({
    ...nothing,
    id: `00000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
    ...alert,
  }));
  const read: (string[] | null)[] = [];
  await answer(page, "/alerts?*", { GET: () => ({ items, total: 120 }) });
  await answer(page, "/alerts/unread", {
    GET: () => ({ count: items.filter(({ is_read }) => !is_read).length, updates: 0 }),
  });
  await answer(page, "/alerts/read", {
    POST: (route) => {
      const { ids } = route.request().postDataJSON() as Schemas["ReadAlerts"];
      read.push(ids ?? null);
      for (const item of items) if (!ids || ids.includes(item.id)) item.is_read = true;
      return null;
    },
  });
  await page.goto("/alerts");
  const main = page.getByRole("main");
  for (const [text] of kinds) await expect(main).toContainText(text);
  await expect(main.getByText("Needs action (20)")).toBeVisible();
  await expect(page.getByRole("link", { name: "Notifications, 20 need an action" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await main.getByRole("button", { name: "Next" }).click();
  await expect(main.getByText("Page 2 of 3").last()).toBeVisible();

  await main
    .getByRole("link", { name: /rose 48%, from \$10/ })
    .first()
    .click();
  await expect(page).toHaveURL(`/cards/${ids.main}`);
  expect(read).toEqual([[items[0]!.id]]);
  await page.goto("/alerts");
  await main.getByRole("link", { name: /Nami OP01-016/ }).click();
  await expect(page).toHaveURL("/worth-buying?q=Nami+OP01-016");
  await page.goto("/alerts");
  await main.getByRole("button", { name: "Mark all as read" }).click();
  await expect(main.getByRole("button", { name: "Mark all as read" })).toBeHidden();
  expect(read.at(-1)).toBeNull();
});

test("ask the assistant, go on asking, and delete the conversation", async ({ page }) => {
  const { ids } = await filled(page);
  const conversation = "00000000-0000-4000-8000-00000000000a";
  const questions: Schemas["QuestionOut"][] = [];
  let isGone = false;
  await answer(page, "/assistant", {
    GET: (): Schemas["Assistant"] => ({
      is_on: true,
      conversations:
        questions.length && !isGone
          ? [{ id: conversation, first_question: questions[0]!.question, created_at: now }]
          : [],
    }),
  });
  await answer(page, "/assistant/questions", {
    POST: (route) => {
      const { question } = route.request().postDataJSON() as Schemas["NewQuestion"];
      const asked: Schemas["QuestionOut"] = {
        id: `00000000-0000-4000-8000-00000000000${questions.length}`,
        conversation_id: conversation,
        question,
        status: "waiting",
        answer: "",
        failure: null,
        lookups: [],
        unsupported: [],
        created_at: now,
      };
      questions.push(asked);
      return asked;
    },
  });
  await answer(page, `/assistant/conversations/${conversation}`, {
    GET: () => questions,
    DELETE: () => {
      isGone = true;
      return null;
    },
  });
  await page.goto("/assistant");
  const main = page.getByRole("main");
  await expect(main.getByRole("button", { name: "Ask", exact: true })).toBeDisabled();
  await main.getByRole("button", { name: "Which cards rose in price recently?" }).click();
  await expect(page).toHaveURL(`/assistant/${conversation}`);
  await expect(main.getByText("Looking through your records…")).toBeVisible();
  Object.assign(questions[0]!, {
    status: "answered",
    answer: `One card rose:\n\n- [Luffy](/cards/${ids.main}) <b>by 48%</b>\n- another\n\nThat is all.`,
    lookups: [
      { name: "price_changes", arguments: {} },
      { name: "price_changes", arguments: {} },
    ],
    unsupported: ["48%"],
  } satisfies Partial<Schemas["QuestionOut"]>);
  await expect(main.getByRole("link", { name: "Luffy" })).toHaveAttribute(
    "href",
    `/cards/${ids.main}`,
  );
  // What the model writes is text, never a part of the page.
  await expect(main).toContainText("<b>by 48%</b>");
  await expect(main).toContainText("Looked up: price changes");
  await expect(main).toContainText("not in the records that were looked up, so check them: 48%");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  for (const [failure, text] of [
    ["unavailable", "No answer came."],
    ["not_set_up", "The key or the account for the assistant does not work."],
    ["refused", "The assistant does not answer this question."],
    ["too_many_steps", "This question took too many steps."],
  ] as const) {
    const field = main.getByLabel("Ask something more");
    await field.fill(`And then ${failure}?`);
    await field.press("Enter");
    await expect(main.getByText("Looking through your records…")).toBeVisible();
    Object.assign(questions.at(-1)!, { status: "failed", failure });
    await expect(main.getByText(text)).toBeVisible();
  }
  await refuse(page, "/assistant/questions", "too_many_questions", 429);
  await main.getByLabel("Ask something more").fill("One more");
  await main.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(main.getByRole("alert")).toContainText("the number of questions for one day");
  await expect(main.getByLabel("Ask something more")).toHaveValue("One more");

  await page.goto("/assistant");
  await main.getByRole("link", { name: /Which cards rose/ }).click();
  await main.getByRole("button", { name: "Delete conversation" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete conversation" }).click();
  await expect(page).toHaveURL("/assistant");
  await expect(main.getByText("Earlier conversations")).toBeHidden();
});

test("look a card up at eBay and PriceCharting, and its certificate at PSA", async ({ page }) => {
  const { ids } = await filled(page);
  const lookups: Schemas["Lookups"] = {
    places: ["ebay", "ebay_sold", "pricecharting"].map((key) => ({ key, name: key })),
    has_certificates: true,
  };
  const url = "https://example.com/offer";
  const item = { title: "A <b>card</b>", url, amount: "12.3456", currency: "USD", grade: "" };
  const found: Record<string, Schemas["FoundOut"][]> = {
    ebay: [
      { ...item, kind: "asking", at: null },
      { ...item, kind: "auction", at: now },
      { ...item, kind: "auction", at: null, currency: "JPY" },
    ],
    ebay_sold: [{ ...item, kind: "sold", at: yesterday }],
    pricecharting: [
      { ...item, kind: "estimate", at: null },
      { ...item, kind: "estimate", at: null, grade: "PSA 10" },
    ],
  };
  await answer(page, "/lookups", { GET: () => lookups });
  const grades: (string | null)[] = [];
  await answer(page, "/cards/*/lookups/*", {
    GET: (route) => {
      const { pathname, searchParams } = new URL(route.request().url());
      grades.push(searchParams.get("grade"));
      return searchParams.get("grade") === "9" ? [] : found[pathname.split("/").at(-1)!]!;
    },
  });
  await page.goto(`/cards/${ids.main}`);
  const panel = page.getByRole("region", { name: "Look it up now" });
  await panel.getByRole("button", { name: "For sale on eBay" }).click();
  await expect(panel).toContainText("These are asking prices and running auctions, not sales.");
  await expect(panel.getByRole("listitem")).toHaveCount(3);
  await expect(panel).toContainText("Highest bid now, ends");
  await expect(panel).toContainText("$12.35");
  await expect(panel).toContainText("A <b>card</b>");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await panel.getByRole("button", { name: "Sold on eBay" }).click();
  await expect(panel).toContainText("Sales of the last 90 days.");
  await panel.getByRole("button", { name: "PriceCharting estimates" }).click();
  await expect(panel).toContainText("Estimate, PSA 10");
  await panel.getByLabel("Grade").selectOption("9");
  await expect(panel).toContainText("Nothing that surely fits was found.");
  await refuse(page, "/cards/*/lookups/*", "source_quota", 503);
  await panel.getByLabel("Grade").selectOption("10");
  await expect(panel.getByRole("alert")).toContainText("allows no more requests today");
  expect(grades).toEqual(["raw", "raw", "raw", "9"]);

  const certificate: Schemas["CertificateOut"] = {
    number: "12345678",
    subject: "TEST CAPTAIN",
    set_name: "TEST SET",
    card_number: "005",
    variety: "",
    year: "2022",
    grade: "10",
    grade_text: "GEM MT 10",
    population: 1234,
    population_higher: 0,
    is_same_grade: true,
  };
  await answer(page, "/cards/*/certificate", { GET: () => certificate });
  await page.goto(`/cards/${ids.graded}`);
  await page.getByRole("button", { name: "Check the certificate at PSA" }).click();
  const paper = page.getByRole("region", { name: "Check the certificate at PSA" });
  await expect(paper).toContainText("PSA: GEM MT 10");
  await expect(paper).toContainText("2022 · TEST SET · 005 · TEST CAPTAIN");
  await expect(paper).toContainText("The same grade as recorded here.");
  await expect(paper).toContainText("1,234 with this grade, 0 with a higher one.");
  certificate.is_same_grade = false;
  certificate.population = null;
  await page.reload();
  await page.getByRole("button", { name: "Check the certificate at PSA" }).click();
  await expect(paper).toContainText("This is not the grade that is recorded here.");
  await expect(paper).not.toContainText("with this grade,");
});

test("choose which entry of the source of graded sales a card is", async ({ page }) => {
  const { ids } = await filled(page);
  const entry = (external_id: string, variety: string): Schemas["EntryOut"] => ({
    external_id,
    title: "Test Captain",
    set_name: "Test Set",
    number: "001",
    variety,
    sales: 5,
    url: `https://example.com/${external_id}`,
    graded: 0,
    ten_value: null,
    print: null,
  });
  const result: Schemas["CollectedOut"] = {
    source: "Example",
    status: "review",
    doubt: "price",
    entry: null,
    candidates: [entry("a", ""), entry("b", "Alternate Art")],
    checked_at: yesterday,
  };
  const chosen: unknown[] = [];
  let checks = 0;
  await answer(page, "/cards/*/graded-sales", {
    GET: (): Schemas["Collected"] => ({ is_on: true, result }),
    PUT: (route) => {
      chosen.push(route.request().postDataJSON());
      Object.assign(result, { status: "confirmed", entry: result.candidates[1], candidates: [] });
      return { is_on: true, result };
    },
  });
  await answer(page, "/cards/*/graded-sales/check", {
    POST: () => {
      checks++;
      return { is_on: true, result };
    },
  });
  await page.goto(`/cards/${ids.main}`);
  const main = page.getByRole("main");
  await expect(main).toContainText("Its sales are not counted.");
  const confirm = main.getByRole("button", { name: "Use this entry" });
  await expect(confirm).toBeDisabled();
  await main.getByRole("radio", { name: /Alternate Art/ }).check();
  // Where the page stands now, the bar at the bottom of a phone covers part of a button.
  await page.evaluate(() => scrollTo(0, 0));
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await confirm.click();
  await expect(main).toContainText("You chose this entry.");
  expect(chosen).toEqual([{ external_id: "b" }]);
  expect(checks).toBe(1);
  await main.getByRole("button", { name: "Check now" }).click();
  await expect.poll(() => checks).toBe(2);
  await main.getByText("Not the right card?").click();
  await main.getByRole("radio", { name: "None of these" }).check();
  await confirm.click();
  await expect.poll(() => chosen.at(-1)).toEqual({ external_id: null });

  // Its entry is known, and its turn has not come yet.
  Object.assign(result, { status: "automatic", entry: entry("a", ""), checked_at: null });
  await page.reload();
  await expect(main).toContainText("its sales have not been read yet");
});

test("get notifications on this device, by Telegram and by email", async ({ page }) => {
  const serverKey = "BAECAwQFBgc";
  // The browser of these tests has no push service. A phone has, and only a phone shows that a
  // notification really arrives.
  await page.addInitScript(() => {
    let subscription: object | null = null;
    const pushManager = {
      getSubscription: async () => subscription,
      subscribe: async ({ applicationServerKey }: { applicationServerKey: string }) => {
        const text = atob(applicationServerKey.replaceAll("-", "+").replaceAll("_", "/"));
        const key = Uint8Array.from(text, (letter) => letter.charCodeAt(0)).buffer;
        const endpoint = "https://push.example.com/1";
        subscription = {
          endpoint,
          options: { applicationServerKey: key },
          unsubscribe: async () => (subscription = null) === null,
          toJSON: () => ({ endpoint, keys: { p256dh: "key", auth: "secret" } }),
        };
        return subscription;
      },
    };
    const registration = { pushManager };
    const define = (target: object, name: string, value: unknown) =>
      Object.defineProperty(target, name, { value, configurable: true });
    define(Notification, "permission", "default");
    define(Notification, "requestPermission", async () => "granted");
    define(navigator, "serviceWorker", {
      ready: Promise.resolve(registration),
      register: async () => registration,
      getRegistration: async () => registration,
      addEventListener: () => undefined,
    });
  });
  await register(page);
  const destinations: Schemas["DestinationOut"][] = [];
  const add = (
    channel: "email" | "telegram" | "push",
    label: string,
    address_hash: string = channel,
  ) =>
    destinations.push({
      id: `00000000-0000-4000-8000-00000000000${destinations.length}`,
      channel,
      label,
      address_hash,
      created_at: now,
      last_sent_at: null,
      failed_at: null,
    });
  await answer(page, "/messages", {
    GET: (): Schemas["Messages"] => ({
      email_ready: true,
      telegram_ready: true,
      push_key: serverKey,
      destinations,
    }),
  });
  await answer(page, "/messages/browsers", {
    POST: () => {
      // SHA-256 of the address above, as the server keeps it.
      add("push", "Chrome, Test", hashOf("https://push.example.com/1"));
      return null;
    },
  });
  await answer(page, "/messages/telegram", {
    POST: (): Schemas["TelegramLink"] => ({ url: "https://t.me/example?start=1" }),
  });
  let started = false;
  await answer(page, "/messages/telegram/check", {
    POST: () => {
      if (started && !destinations.some(({ channel }) => channel === "telegram"))
        add("telegram", "Ada");
      return null;
    },
  });
  await answer(page, "/messages/email", { POST: () => null });
  await answer(page, "/messages/*/test", { POST: () => null });
  await answer(page, "/messages/00000000-0000-4000-8000-*", {
    DELETE: (route) => {
      const id = route.request().url().split("/").at(-1);
      destinations.splice(
        destinations.findIndex((item) => item.id === id),
        1,
      );
      return null;
    },
  });
  await page.goto("/settings#messages");
  const ways = page.getByRole("region", { name: "Notifications" });
  await ways.getByRole("button", { name: "Turn on here" }).click();
  await expect(ways.getByText("Notifications arrive on this device.")).toBeVisible();
  await ways.getByRole("button", { name: "Connect Telegram" }).click();
  await expect(ways.getByRole("link", { name: "Open Telegram" })).toHaveAttribute(
    "href",
    "https://t.me/example?start=1",
  );
  await expect(ways.getByText("Waiting for Start in Telegram")).toBeVisible();
  await expectAccessible(page);
  started = true;
  await expect(ways.getByRole("button", { name: "Remove Telegram" })).toBeVisible();
  await ways.getByRole("button", { name: "Turn on", exact: true }).click();
  await expect(ways.getByText("We sent a link to")).toBeVisible();

  const telegram = ways.getByRole("listitem").filter({ hasText: "Telegram" });
  await telegram.getByRole("button", { name: "Send a test" }).click();
  await expect(telegram).toContainText("Sent. It should arrive within a minute.");
  await refuse(page, "/messages/*/test", "not_delivered", 502);
  await telegram.getByRole("button", { name: "Send a test" }).click();
  await expect(telegram.getByRole("alert")).toContainText("The message could not be sent.");
  await expectNoSidewaysScroll(page);
  await ways.getByRole("button", { name: "Remove Telegram" }).click();
  await expect(ways.getByRole("button", { name: "Connect Telegram" })).toBeVisible();
});

test("change the password, which ends all other sessions", async ({ page, browser }) => {
  const email = await register(page);
  const other = await browser.newContext();
  const phone = await other.newPage();
  await phone.goto("/login");
  await phone.getByLabel("Email").fill(email);
  await phone.getByLabel("Password").fill(password);
  await phone.getByRole("button", { name: "Sign in" }).click();
  await expect(phone).toHaveURL("/");

  await page.goto("/settings");
  await page.getByRole("button", { name: "Sign out all other devices" }).click();
  await expect(page.getByRole("button", { name: "Sign out all other devices" })).toBeHidden();
  await phone.goto("/cards");
  await expect(phone).toHaveURL(/\/login/);

  const next = "a completely different sentence";
  await page.getByLabel("Current password").fill("not the password at all");
  await page.getByLabel("New password").fill(next);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("The current password is wrong.")).toBeVisible();
  await page.getByLabel("Current password").fill(password);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("Password changed. Other devices are signed out.")).toBeVisible();

  await phone.goto("/login");
  await phone.getByLabel("Email").fill(email);
  await phone.getByLabel("Password").fill(password);
  await phone.getByRole("button", { name: "Sign in" }).click();
  await expect(phone.getByText("The email or password is wrong.")).toBeVisible();
  await phone.getByLabel("Password").fill(next);
  await phone.getByRole("button", { name: "Sign in" }).click();
  await expect(phone).toHaveURL("/");
  await other.close();
});

test("remove a card and a sale from the page of the card", async ({ page }) => {
  const { ids } = await filled(page);
  await page.goto(`/cards/${ids.main}`);
  const main = page.getByRole("main");
  const all = main.getByRole("button", { name: /^Show all 18/ });
  await expect(all).toBeVisible();
  await main
    .getByRole("button", { name: /^(Remove|Delete).*\$/ })
    .first()
    .click();
  await expect(main.getByRole("button", { name: /^Show all 17/ })).toBeVisible();

  await main.getByRole("button", { name: "More actions" }).filter({ visible: true }).click();
  await page.getByRole("menuitem", { name: "Remove" }).click();
  const sure = page.getByRole("dialog");
  await expect(sure).toContainText("This cannot be undone.");
  await sure.getByRole("button", { name: "Cancel" }).last().click();
  await expect(sure).toBeHidden();
  await main.getByRole("button", { name: "More actions" }).filter({ visible: true }).click();
  await page.getByRole("menuitem", { name: "Remove" }).click();
  await sure.getByRole("button", { name: "Remove" }).click();
  await expect(page).toHaveURL("/cards");
  await page.goto(`/cards/${ids.main}`);
  await expect(main.getByRole("alert")).toContainText("no longer exists");
});

test("read how the recommendation for a card changed", async ({ page }) => {
  const { ids } = await filled(page);
  const { advice } = await send<Schemas["CardAdvice"]>(page, "GET", `/cards/${ids.main}/advice`);
  const past: Schemas["PastAdviceOut"][] = [
    { created_at: now, method: "5", currency: "USD", raw_value: "100.5", advice },
    {
      created_at: yesterday,
      method: "4",
      currency: "USD",
      raw_value: null,
      advice: { ...advice, category: "monitor" },
    },
  ];
  await answer(page, "/cards/*/advice/history", { GET: () => past });
  await page.goto(`/cards/${ids.main}`);
  const main = page.getByRole("main");
  await main.getByText("Recommendation history").click();
  await expect(main.getByText("Monitor the price")).toBeVisible();
  await expect(main.getByText("RAW $100.50")).toBeVisible();
  await expectNoSidewaysScroll(page);
});

test("change how a file is read, and throw the import away", async ({ page }) => {
  await register(page);
  await startImport(page);
  const main = page.getByRole("main");
  const add = main.getByRole("button", { name: /^(Add|Nothing)/ });
  await expect(add).toHaveText("Add 3 items");
  const currency = main.getByLabel("Currency of the costs");
  await currency.selectOption("JPY");
  await expect(currency).toBeEnabled();
  await expect(currency).toHaveValue("JPY");
  const zero = main.getByLabel("A cost of 0 means unknown");
  const before = await zero.isChecked();
  await zero.click();
  await expect(zero).toBeEnabled();
  await expect(zero).toBeChecked({ checked: !before });
  await main.getByLabel("Language when a row does not say").selectOption("ja");
  await expect(main.getByText(/Japanese/).first()).toBeVisible();
  await main.getByText("Columns", { exact: true }).click();
  // Without a quantity, every row is one card.
  await main.getByLabel("Quantity", { exact: true }).selectOption("");
  await expect(add).toHaveText("Add 2 items");
  await page.reload();
  await expect(add).toHaveText("Add 2 items");
  await expect(currency).toHaveValue("JPY");
  await expectNoSidewaysScroll(page);
  await main.getByRole("button", { name: "Discard" }).click();
  await expect(page).toHaveURL("/import");
  await expect(main.getByText("Not saved yet")).toHaveCount(0);
  expect(await send<Schemas["CardPage"]>(page, "GET", "/cards?limit=1")).toMatchObject({
    total: 0,
  });
});

test("take a card out of a submission, and delete the submission", async ({ page }) => {
  const { ids } = await filled(page);
  await page.goto(`/submissions/${ids.submission}`);
  const main = page.getByRole("main");
  const drop = main.getByRole("button", { name: /^Take .*Luffy.* out$/ });
  await drop.click();
  await expect(drop).toBeHidden();
  await expect(main.getByText(/no cards/)).toBeVisible();
  await main.getByRole("button", { name: "Delete submission" }).click();
  const sure = page.getByRole("dialog", { name: "Delete" });
  await expect(sure).toContainText("The cards stay in your collection.");
  await sure.getByRole("button", { name: "Delete submission" }).click();
  await expect(page).toHaveURL("/submissions");
  await expect(main.getByRole("link", { name: "January" })).toHaveCount(0);
  await page.goto(`/cards/${ids.main}`);
  await expect(main.getByRole("heading", { level: 1 })).toContainText("Luffy");
});

test("say what is needed before a card can be added, and why a camera does not start", async ({
  page,
}) => {
  await register(page);
  await page.goto("/cards/new");
  const main = page.getByRole("main");
  await expect(main.getByRole("link", { name: "Create" })).toHaveAttribute("href", "/");
  await expect(main.getByRole("textbox")).toHaveCount(0);

  await page.goto("/scan");
  for (const [name, text] of [
    ["NotAllowedError", "The camera is blocked for this site."],
    ["NotFoundError", "No camera was found on this device."],
    ["AbortError", "The camera did not start."],
  ] as const) {
    await page.evaluate((name) => {
      navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException("", name));
    }, name);
    await main.getByRole("button", { name: "Open camera" }).first().click();
    const camera = page.getByRole("dialog");
    await expect(camera.getByRole("alert")).toContainText(text);
    await page.keyboard.press("Escape");
    await expect(camera).toBeHidden();
  }
});
