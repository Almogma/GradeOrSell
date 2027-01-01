import { createHmac } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import {
  expectAccessible,
  expectNoSidewaysScroll,
  failOnPageErrors,
  openPage,
  password,
  register,
} from "./helpers";

failOnPageErrors(test);

/** A phone keeps the filters of a list behind a button. */
async function openFilters(page: Page) {
  const button = page.getByRole("button", { name: /^Filters/ });
  if ((page.viewportSize()?.width ?? 0) >= 1024) return;
  await expect(button).toBeVisible();
  if ((await button.getAttribute("aria-expanded")) === "false") {
    await button.click();
  }
}

async function signOut(page: Page) {
  await page.getByRole("button", { name: /^Account/ }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
}

async function createBinder(page: Page) {
  await page.getByRole("button", { name: "Create collection" }).click();
  await page.getByLabel("Name").fill("Binder");
  await page.getByRole("button", { name: "Create collection" }).click();
  // Leaving the page before the answer would cancel the request.
  await expect(page.getByRole("main").getByText("Binder").first()).toBeVisible();
}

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

  await signOut(page);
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
  await expect(
    page.getByRole("heading", { name: "Start with your first collection" }),
  ).toBeVisible();
});

/** Invented rows, in the layout of a collection app's export. */
const spreadsheet = [
  "Portfolio Name,Category,Set,Product Name,Card Number,Rarity,Grade,Card Condition,Quantity,Average Cost Paid",
  "Main,One Piece,Romance Dawn,Nami (016),OP01-016,R,Ungraded,Near Mint,3,0",
  "Main,One Piece,Romance Dawn,Nami (016) (Alternate Art) (JP),OP01-016,R,PSA 10.0 GEM - MT,Near Mint,1,40",
  "Main,One Piece,Romance Dawn,Nani (016) (Parallel),OP01-016,R,Ungraded,Near Mint,1,0",
  "Main,Pokemon,Base Set,Booster Box,,,Ungraded,Near Mint,1,0",
  "Sell,One Piece,Romance Dawn,Nami (016),OP01-016,R,Ungraded,Near Mint,2,0",
].join("\n");

test("import a spreadsheet, fix a row, browse and undo", async ({ page }) => {
  await register(page);
  await page.goto("/cards");
  await expect(page.getByRole("heading", { name: "No cards yet" })).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Import" }).first().click();
  await expectAccessible(page);
  await page
    .getByLabel("Choose a file")
    .setInputFiles({ name: "cards.csv", mimeType: "text/csv", buffer: Buffer.from(spreadsheet) });

  await expect(page.getByLabel("List that repeats the others")).toHaveValue("Main");
  await expect(page.getByRole("button", { name: "Add 5 items" })).toBeVisible();
  await expect(page.getByText("This number is already “Nami”")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("textbox", { name: "Name" }).fill("Nami (Parallel)");
  await page.getByRole("button", { name: "Apply" }).click();
  await page.getByRole("button", { name: "Add 6 items" }).click();
  await expect(page.getByRole("heading", { name: "6 items were added" })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("link", { name: "View cards" }).click();
  await expect(page.getByText("6 items")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await openFilters(page);
  await page.getByLabel("Type").selectOption("sealed");
  await expect(page.getByRole("link", { name: /Booster Box/ })).toBeVisible();
  await expect(page.getByText("1 item", { exact: true })).toBeVisible();
  await page.getByLabel("Type").selectOption("graded");
  await page.getByRole("link", { name: /Nami/ }).click();
  const facts = page.getByRole("region", { name: "Card details" });
  await expect(facts.getByText(/^PSA/)).toBeVisible();
  await expect(facts.getByText(/40\.00/)).toBeVisible();

  await page.goto("/import");
  await page.getByRole("link", { name: /cards.csv/ }).click();
  await page.getByRole("button", { name: "Undo this import" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Undo this import" }).click();
  await expect(page.getByText("6 removed. 0 stayed")).toBeVisible();
});

test("fill in what cards cost in a file and take it back", async ({ page }) => {
  await register(page);
  const send = async (name: string, content: string) => {
    await page.goto("/import");
    await page
      .getByLabel("Choose a file")
      .setInputFiles({ name, mimeType: "text/csv", buffer: Buffer.from(content) });
  };
  await send("cards.csv", spreadsheet);
  await page.getByRole("button", { name: "Add 5 items" }).click();
  await expect(page.getByRole("heading", { name: "5 items were added" })).toBeVisible();

  // The columns of our own export that matter here.
  const { items } = await (await page.request.get("/api/v1/cards?q=Booster")).json();
  const { id, card } = items[0];
  const row = (price: string) =>
    [
      "Item type,Game,Set,Name,Number,Language,Rarity,Artwork,Detail,Purchase price,Currency,Copy id",
      ["sealed", "Pokemon", card.set_name, card.name, "", "English", ""]
        .concat("Standard", "", price, "EUR", id)
        .join(","),
    ].join("\n");
  await send("filled.csv", row("12.50"));
  await expect(page.getByRole("heading", { name: "Changes to cards you have" })).toBeVisible();
  await expect(page.getByText("€12.50")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Update 1 item" }).click();
  await expect(page.getByRole("heading", { name: "1 item was updated" })).toBeVisible();

  // A known price is only replaced on request.
  await send("changed.csv", row("15"));
  await expect(page.getByText("1 card keeps its value")).toBeVisible();
  await expect(page.getByRole("button", { name: "Nothing to add" })).toBeDisabled();
  await page.getByLabel(/When the file has a value/).selectOption("replace");
  await expect(page.getByText("€15.00 instead of €12.50")).toBeVisible();
  await page.getByRole("button", { name: "Update 1 item" }).click();
  await page.getByRole("button", { name: "Undo this import" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Undo this import" }).click();
  await expect(page.getByText("1 have their earlier values again")).toBeVisible();
  await page.goto(`/cards/${id}`);
  await expect(
    page.getByRole("region", { name: "Card details" }).getByText(/12\.50/),
  ).toBeVisible();
});

test("the assistant says that it is off", async ({ page }) => {
  await register(page);
  await openPage(page, "Assistant");
  await expect(page.getByRole("heading", { name: "The assistant is not turned on" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("record completed sales from a file and take them back", async ({ page }) => {
  await register(page);
  await page.goto("/import");
  await page
    .getByLabel("Choose a file")
    .setInputFiles({ name: "cards.csv", mimeType: "text/csv", buffer: Buffer.from(spreadsheet) });
  await page.getByRole("button", { name: "Add 5 items" }).click();
  await expect(page.getByRole("heading", { name: "5 items were added" })).toBeVisible();

  await page.goto("/import");
  await page.getByRole("link", { name: "Import completed sales instead" }).click();
  await expect(page.getByRole("link", { name: /Download a file/ })).toBeVisible();
  await expectAccessible(page);
  const row = "Romance Dawn,OP01-016,Nami,2025-06-01,USD,PSA,10";
  const sales = [
    "Set,Number,Name,Date sold,Currency,Grading company,Grade,Sold price,Sale type",
    `${row},120,`,
    `${row},999,Asking price`,
  ].join("\n");
  await page
    .getByLabel("Choose a file")
    .setInputFiles({ name: "sales.csv", mimeType: "text/csv", buffer: Buffer.from(sales) });
  await expect(page.getByText("This is not a completed sale.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Nothing to record" })).toBeDisabled();
  await page.getByLabel("Every row in this file is a completed sale").check();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Record 1 sale" }).click();
  await expect(page.getByText("1 sale was recorded")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("Earlier files")).toBeHidden();
});

test("record past PSA results from a file and take them back", async ({ page }) => {
  await register(page);
  await page.goto("/import");
  await page
    .getByLabel("Choose a file")
    .setInputFiles({ name: "cards.csv", mimeType: "text/csv", buffer: Buffer.from(spreadsheet) });
  await page.getByRole("button", { name: "Add 5 items" }).click();
  await expect(page.getByRole("heading", { name: "5 items were added" })).toBeVisible();

  await page.goto("/submissions");
  await page.getByRole("link", { name: "Import PSA results" }).click();
  await expect(page.getByRole("link", { name: /Download a file/ })).toBeVisible();
  const row = "Romance Dawn,OP01-016,Nami";
  const past = [
    "Set,Number,Name,Certification number,Grade",
    `${row},10000001,GEM MT 10`,
    `${row},10000002,MINT 9`,
    `${row},10000003,Pending`,
  ].join("\n");
  await page
    .getByLabel("Choose a file")
    .setInputFiles({ name: "past.csv", mimeType: "text/csv", buffer: Buffer.from(past) });
  await expect(page.getByText("The grade could not be understood.")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Record 2 results" }).click();

  await expect(page.getByRole("heading", { name: "past" })).toBeVisible();
  const main = page.getByRole("main");
  await expect(main).toContainText("1 of 2");
  await expect(main).toContainText("10000001");
  await expect(main.getByRole("button", { name: "Save results" })).toBeHidden();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await main.getByRole("button", { name: "Delete submission" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete submission" }).click();
  await expect(page).toHaveURL("/submissions");
  await expect(page.getByText("past", { exact: true })).toBeHidden();
});

test("names of any length never make a page wider than the screen", async ({ page }) => {
  await register(page);
  await createBinder(page);
  await page.goto("/cards/new");
  const name = "Luffy-Tarou".repeat(9);
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page.getByLabel("Card number").fill("OP01-".repeat(6));
  await page.getByLabel("Set code").fill("OP01");
  await page.getByLabel("Price paid").fill("123456.78");
  await page.getByRole("button", { name: "Add card" }).click();
  await expect(page.getByText("1 item", { exact: true })).toBeVisible();
  await expectNoSidewaysScroll(page);
  const views = ["/", "/cards?view=grid", "/opportunities", "/graded-prices", "/submissions"];
  for (const view of views) {
    await page.goto(view);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectNoSidewaysScroll(page);
  }
  await page.goto("/cards");
  await page.getByRole("link", { name }).click();
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await expectNoSidewaysScroll(page);
});

test("add, change, move and remove cards by hand", async ({ page }) => {
  await register(page);
  for (const name of ["Binder", "Box"]) {
    await page.getByRole("button", { name: /Create collection|New collection/ }).click();
    await page.getByLabel("Name").fill(name);
    await page.getByRole("button", { name: "Create collection" }).click();
    await expect(page.getByRole("link", { name })).toBeVisible();
  }
  await page.goto("/cards/new");
  await page.getByLabel("Name", { exact: true }).fill("Monkey.D.Luffy");
  await page.getByLabel("Card number").fill("OP05-119");
  await page.getByLabel("Set code").fill("OP05");
  await page.getByLabel("Copies").fill("2");
  await page.getByLabel("Price paid").fill("12.50");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Add card" }).click();
  await expect(page.getByText("2 items")).toBeVisible();

  await page.getByRole("link", { name: /Luffy/ }).first().click();
  const facts = page.getByRole("region", { name: "Card details" });
  await expect(facts.getByText("$12.50")).toBeVisible();
  await page.getByRole("button", { name: "Edit" }).click();
  await expect(page.getByRole("heading", { name: "Edit" })).toBeFocused();
  await page.getByLabel("Condition").selectOption("near_mint");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
  await expect(facts.getByText("Near mint")).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("main").getByRole("link", { name: "Collection", exact: true }).click();
  await expect(page.getByRole("row", { name: /Luffy.*Near mint/ })).toBeVisible();
  await page.getByLabel("Select all on this page").check();
  await page.getByRole("button", { name: "Move to" }).click();
  await page.getByRole("menuitem", { name: "Box" }).click();
  await expect(page.getByText("2 items", { exact: true })).toBeVisible();
  await expect(page.getByText("2 items moved to Box", { exact: true })).toBeVisible();
  const { items } = await (await page.request.get("/api/v1/cards")).json();
  expect(items.map((item: { collection_name: string }) => item.collection_name)).toEqual([
    "Box",
    "Box",
  ]);

  await page.getByLabel("Select all on this page").check();
  await page.getByRole("button", { name: "Remove" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(page.getByRole("heading", { name: "No cards yet" })).toBeVisible();
});

test("choose the right product for a price", async ({ page }) => {
  await register(page);
  await createBinder(page);
  await page.goto("/cards/new");
  await page.getByLabel("Name", { exact: true }).fill("Test Pirate");
  await page.getByLabel("Card number").fill("TS01-001");
  await page.getByLabel("Set code").fill("TS01");
  await page.getByRole("button", { name: "Add card" }).click();

  // No source is on in this environment, so the answers are invented here.
  const product = {
    id: "00000000-0000-7000-8000-000000000001",
    name: "Test Pirate (Parallel)",
    set_name: "Test Set",
    number: "TS01-001",
    finish: "Foil",
    url: "https://example.com/1",
    amount: "12.5",
    value: "12.5",
    low: "9",
    currency: "USD",
    seen_at: "2026-01-02T20:00:00Z",
  };
  const review = {
    source: "Invented source",
    is_near_mint: true,
    status: "review",
    product: null,
    history: [
      { observed_at: "2025-06-01T20:00:00Z", amount: "8" },
      { observed_at: "2025-12-01T20:00:00Z", amount: "12.5" },
    ],
    changes: [{ days: 365, before: "10", fraction: "0.25" }],
    candidates: [product],
  };
  let answer: object = review;
  await page.route("**/api/v1/cards/*/price", async (route) => {
    if (route.request().method() === "PUT") {
      expect(route.request().postDataJSON()).toEqual({ product_id: product.id });
      answer = { ...review, status: "confirmed", product };
    }
    await route.fulfill({ json: answer });
  });
  await page.getByRole("link", { name: /Test Pirate/ }).click();
  await expect(page.getByText("Several products could be this card.")).toBeVisible();
  await page.getByRole("radio", { name: /Parallel/ }).check();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Use this product" }).click();
  await expect(page.getByText("An estimate for an ungraded Near Mint card")).toBeVisible();
  await expect(page.getByText("$12.50").first()).toBeVisible();
  // It did not move for months, so the change is in the whole history.
  await expect(page.getByText("$12.50 all the time")).toBeVisible();
  await page.getByRole("button", { name: "MAX: Everything" }).click();
  await expect(page.getByRole("img", { name: /between \$8.00 and \$12.50/ })).toBeVisible();
  await expect(page.getByText("+56%")).toBeVisible();
  await expect(page.getByText("+$4.50")).toBeVisible();

  // The estimate is $12.50, so $20 is a price to rise to and $5 one to fall to.
  const target = page.getByRole("region", { name: "Tell me at a price" });
  await target.getByLabel("Price in USD").fill("20");
  await target.getByRole("button", { name: "Set target" }).click();
  await expect(target.getByText("when the RAW price rises to $20.00")).toBeVisible();
  await target.getByRole("button", { name: "Remove target" }).click();
  await target.getByLabel("Price in USD").fill("5");
  await target.getByRole("button", { name: "Set target" }).click();
  await page.reload();
  await expect(target.getByText("when the RAW price falls to $5.00")).toBeVisible();
  await expectAccessible(page);
});

test("see what the whole collection is worth", async ({ page }) => {
  await register(page);
  await createBinder(page);
  await expect(page.getByText("Allocation")).toBeHidden();

  // No source is on in this environment, so the answers are invented here.
  await page.route("**/api/v1/portfolio", async (route) => {
    const empty = await (await route.fetch()).json();
    const part = (key: string | null, name: string, amount: string) => ({
      key,
      name,
      copies: 2,
      priced: 2,
      amount,
    });
    await route.fulfill({
      json: {
        ...empty,
        copies: 4,
        priced: 4,
        currency: "USD",
        estimate_total: "400",
        by_kind: [part("card", "card", "300"), part("sealed", "sealed", "100")],
        by_set: [part("x", "Test Set", "320"), part(null, "", "80")],
      },
    });
  });
  await page.route("**/api/v1/portfolio/history?*", async (route) => {
    const days = new URL(route.request().url()).searchParams.get("days");
    await route.fulfill({
      json: {
        currency: "USD",
        copies: 3,
        priced: 4,
        rate_day: null,
        points: [
          { at: "2026-01-01T00:00:00Z", amount: days === "365" ? "200" : "320" },
          { at: "2026-01-31T00:00:00Z", amount: "400" },
        ],
      },
    });
  });
  const mover = {
    card_id: "00000000-0000-7000-8000-000000000001",
    name: "Test Pirate",
    number: "TS01-001",
    set_name: "Test Set",
    copies: 2,
    before: "10",
    amount: "15",
    fraction: "0.5",
  };
  await page.route("**/api/v1/portfolio/movers?*", (route) =>
    route.fulfill({ json: { currency: "USD", up: [mover], down: [] } }),
  );
  await page.reload();
  await expect(page.getByText("+$80.00")).toBeVisible();
  await expect(page.getByText("The price change of the 3 of 4 items")).toBeVisible();
  await expect(page.getByRole("link", { name: /Test Pirate.*\+\$5\.00/ })).toBeVisible();
  await page.getByRole("group", { name: "Period" }).getByRole("button", { name: /^1Y/ }).click();
  await expect(page.getByText("+$200.00")).toBeVisible();
  await expect(page.getByRole("table", { name: "Allocation" })).toBeVisible();
  await page.getByLabel("Type").selectOption("sealed");
  // Nothing sealed is there without the invented answer.
  await expect(page.getByText("Allocation")).toBeHidden();
  await page.getByLabel("Type").selectOption("");
  await page.getByRole("group", { name: "Divide by" }).getByRole("button", { name: "Set" }).click();
  await expect(page.getByText("All others")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("work out whether grading a card pays off", async ({ page }) => {
  await register(page);
  await createBinder(page);
  await page.goto("/cards/new");
  await page.getByLabel("Name", { exact: true }).fill("Test Pirate");
  await page.getByLabel("Card number").fill("TS01-001");
  await page.getByLabel("Set code").fill("TS01");
  await page.getByRole("button", { name: "Add card" }).click();
  await page.getByRole("link", { name: /Test Pirate/ }).click();

  // The worked example of docs/GRADING_ECONOMICS.md. The numbers are invented.
  await expect(page.getByText("Fill in the RAW value")).toBeVisible();
  await page.getByLabel("RAW value").fill("100");
  // Until the user types a fee, the price list counts.
  await expect(page.getByText("PSA level: Value.")).toBeVisible();
  await page.getByLabel("I am a Collectors Club member").check();
  await expect(page.getByText("PSA level: Bulk.")).toBeVisible();
  await expect(page.getByLabel("Grading fee")).toHaveAttribute("placeholder", "31.99");
  await page.getByLabel("Grading fee").fill("25");
  await page.getByLabel("Sending to the company").fill("");
  await page.getByLabel("Shipping back").fill("15");
  await page.getByLabel("Selling fees, %").fill("13");
  await page.getByLabel("Cost per sale").fill("5");
  await page.getByLabel("Chance of PSA 10, %").fill("40");
  await expect(page.getByText("no expected result yet")).toBeVisible();
  for (const [grade, value, chance] of [
    ["10", "300", "40"],
    ["9", "110", "45"],
    ["8", "80", "15"],
  ] as const) {
    await page.getByLabel(`Value at PSA ${grade}`).fill(value);
    await page.getByLabel(`Chance of PSA ${grade}, %`).fill(chance);
  }
  await expect(page.getByText("+$30.90", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("when the chance of the top grade is 22%")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Enough recorded sales take the place of a value that is not filled in.
  await page.getByLabel("Value at PSA 10").fill("");
  await expect(page.getByText("no expected result yet")).toBeVisible();
  // The search opens on eBay's site, which the tests must not visit.
  await page.context().route("https://www.ebay.com/**", (route) => route.fulfill({ body: "" }));
  const [ebay] = await Promise.all([
    page.waitForEvent("popup"),
    page.getByRole("link", { name: "PSA 10" }).click(),
  ]);
  expect(new URL(ebay.url()).searchParams.get("LH_Sold")).toBe("1");
  await ebay.close();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByLabel("Grading company")).toHaveValue("PSA");
  for (const [row, price] of ["290", "300", "340"].entries()) {
    const sale = dialog.getByRole("group", { name: `Sale ${row + 1}` });
    await sale.getByLabel("Price").fill(price);
    await sale.getByLabel("Date sold").fill(new Date().toISOString().slice(0, 10));
  }
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Save", exact: true }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Average $310.00")).toBeVisible();
  await expect(page.getByText("Median of 3 sales")).toBeVisible();
  await expect(page.getByText("Medium: fewer than 5 sales").first()).toBeVisible();
  const market = page.getByRole("region", { name: "Market", exact: true });
  await market.getByRole("button", { name: "Graded" }).click();
  await expect(market.getByRole("img", { name: /between \$290.00 and \$340.00/ })).toBeVisible();
  await expect(page.getByText("+$30.90", { exact: true }).first()).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByLabel("Value at PSA 10").fill("300");

  await page.getByRole("button", { name: "Save for this card" }).click();
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Value at PSA 10")).toHaveValue("300");
  await expect(page.getByText("+$30.90", { exact: true }).first()).toBeVisible();

  // The same numbers give the advice, here and in the list.
  const advice = page.getByRole("region", { name: "Recommendation" });
  await expect(advice).toContainText("Consider grading");
  await expect(advice.getByText("Grading brings $30.90 more on average")).toBeVisible();
  await expect(advice.getByText("$145.98")).toBeVisible();
  await openPage(page, "Recommendations");
  await expect(page.getByRole("row", { name: /Test Pirate/ })).toContainText("Consider grading");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // A second card, to compare with.
  await page.evaluate(async () => {
    const send = (path: string, body?: object) =>
      fetch(`/api/v1${path}`, {
        method: body ? "POST" : "GET",
        headers: { "content-type": "application/json" },
        body: body && JSON.stringify(body),
      }).then((response) => response.json());
    const [{ id }] = await send("/collections");
    const card = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    await send("/cards", {
      card: { ...card, number: "T1-002", name: "Other Pirate", rarity: "R" },
      copy_info: { collection_id: id },
      quantity: 1,
    });
  });
  await page.reload();
  await page.getByLabel("Compare Test Pirate").check();
  await page.getByLabel("Compare Other Pirate").check();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("link", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("row", { name: /Expected benefit/ })).toContainText("+$30.90");
  await expect(page.getByRole("row", { name: /Expected benefit/ })).toContainText("Not known");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("main").getByRole("link", { name: "Recommendations" }).click();

  await openFilters(page);
  await page.getByLabel("Recommendation").selectOption("sell_raw");
  await expect(page.getByText("No cards match these filters.")).toBeVisible();
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  await page.getByRole("button", { name: "Usual costs" }).click();
  await expect(page.getByLabel("Grading fee")).toHaveValue("25");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();

  // Send it, and record the grade that came back.
  await openPage(page, "Submissions");
  await page.getByRole("button", { name: "New submission" }).click();
  await page.getByLabel("Name").fill("January");
  await page.getByRole("button", { name: "Create submission" }).click();
  await page.getByLabel("Budget, USD").fill("39");
  await page.getByRole("button", { name: "Show", exact: true }).click();
  await expect(page.getByText("fits into this budget")).toBeVisible();
  await page.getByLabel("Budget, USD").fill("40");
  await page.getByRole("button", { name: "Show", exact: true }).click();
  await expect(page.getByText("1 card fits, for $40.00.")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Add all" }).click();
  await expect(page.getByText("+$30.90").first()).toBeVisible();
  await page.getByLabel("Status").selectOption("shipped");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByLabel("Grade of Test Pirate").selectOption("10");
  await page.getByLabel("Certification number of Test Pirate").fill("12345678");
  await page.getByRole("button", { name: "Save results" }).click();
  await expect(page.getByText("+$134.00").first()).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("main").getByRole("link", { name: "Submissions" }).click();
  await expect(page.getByRole("heading", { name: "Your own results" })).toBeVisible();
  await expectAccessible(page);
  await openPage(page, "Collection");
  await expect(page.getByRole("row", { name: /Test Pirate/ })).toContainText("PSA 10");
});

test("choose what to be alerted about", async ({ page }) => {
  await register(page);
  await page.getByRole("banner").getByRole("link", { name: "Notifications" }).click();
  await expect(page.getByText("You are up to date.")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Notification rules" }).click();
  await expectAccessible(page);
  await page.getByLabel("Change within a week").fill("35");
  await page.getByLabel("A price source that stops").uncheck();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();

  await page.reload();
  await page.getByRole("button", { name: "Notification rules" }).click();
  await expect(page.getByLabel("Change within a week")).toHaveValue("35");
  await expect(page.getByLabel("A price source that stops")).not.toBeChecked();
});

test("one tap at the top of a page changes between light and dark", async ({ page }) => {
  await register(page);
  const body = page.locator("body");
  await page.getByRole("button", { name: "Switch to dark" }).click();
  await expect(body).toHaveCSS("background-color", "rgb(11, 15, 23)");
  await page.goto("/settings");
  await expect(body).toHaveCSS("background-color", "rgb(11, 15, 23)");
  await expect(page.getByLabel("Appearance")).toHaveValue("dark");
  await page.getByRole("button", { name: "Switch to light" }).click();
  await expect(body).toHaveCSS("background-color", "rgb(245, 246, 249)");
  await expect(page.getByLabel("Appearance")).toHaveValue("light");
  await page.getByLabel("Appearance").selectOption("dark");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("button", { name: "Switch to light" })).toBeVisible();
  await expectNoSidewaysScroll(page);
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
  // The title arrives after the page, and there is none for a moment.
  await expect(page).toHaveTitle(/הגדרות/);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(11, 15, 23)");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "he");
  await expect(page.locator("select[name=currency]")).toHaveValue("ILS");
});

/** What an authenticator app shows for this key. */
function codeFor(secret: string, moment: number): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret].map((x) => alphabet.indexOf(x).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)));
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(moment / 30_000)));
  const digest = createHmac("sha1", key).update(step).digest();
  const number = digest.readUInt32BE(digest[digest.length - 1]! & 15) & 0x7fffffff;
  return String(number % 1_000_000).padStart(6, "0");
}

test("sign in with a second step, and turn it off with a recovery code", async ({ page }) => {
  const email = await register(page);
  await page.goto("/settings");
  await page.getByRole("button", { name: "Set it up" }).click();
  await page.getByLabel("Your password").fill(password);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("img", { name: "QR code" })).toBeVisible();
  await expectAccessible(page);
  const secret = await page.getByLabel("type this key").inputValue();
  await page.getByLabel("6-digit code").fill(codeFor(secret, Date.now()));
  await page.getByRole("button", { name: "Turn on" }).click();

  const codes = page.getByRole("list", { name: "Recovery codes" }).locator("li");
  await expect(codes).toHaveCount(10);
  const recoveryCode = await codes.first().innerText();
  await expectAccessible(page);
  await page.getByRole("button", { name: "I saved them" }).click();
  await expect(page.getByText("Two-step sign-in is on")).toBeVisible();

  await signOut(page);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByLabel("Code from your authenticator app")).toBeFocused();
  await expectAccessible(page);
  await page.getByLabel("Code from your authenticator app").fill("000000");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The code is wrong")).toBeVisible();
  // The server accepts the next code already, so there is no need to wait for it.
  const next = codeFor(secret, Date.now() + 30_000);
  await page.getByLabel("Code from your authenticator app").fill(next);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(
    page.getByRole("heading", { name: "Start with your first collection" }),
  ).toBeVisible();

  await page.goto("/settings");
  await page.getByRole("button", { name: "Turn off" }).click();
  await page.getByLabel("Your password").fill(password);
  await page.getByLabel("Code from your authenticator app").fill(recoveryCode);
  await page.getByRole("dialog").getByRole("button", { name: "Turn off" }).click();
  await expect(page.getByText("Two-step sign-in is off")).toBeVisible();
});

test("see where the account is signed in, and sign another device out", async ({
  page,
  browser,
}) => {
  const email = await register(page);
  const lost = await (
    await browser.newContext({
      userAgent: "Mozilla/5.0 (Linux; Android 16; Pixel 9) Chrome/144.0 Mobile Safari/537.36",
    })
  ).newPage();
  await lost.goto("/login");
  await lost.getByLabel("Email").fill(email);
  await lost.getByLabel("Password").fill(password);
  await lost.getByRole("button", { name: "Sign in" }).click();
  await expect(
    lost.getByRole("heading", { name: "Start with your first collection" }),
  ).toBeVisible();

  await page.goto("/settings");
  const devices = page.getByRole("region", { name: "Signed-in devices" });
  await expect(devices.getByRole("listitem")).toHaveCount(2);
  await expect(devices.getByText("This device")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await devices.getByRole("button", { name: "Sign out Chrome, Android" }).click();
  await expect(devices.getByRole("listitem")).toHaveCount(1);

  await lost.goto("/settings");
  await expect(lost).toHaveURL(/\/login/);
  await lost.context().close();
});

test("a password that is easy to guess is refused", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Your name").fill("Ada");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("password1234");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("This password is too easy to guess")).toBeVisible();
});

test("download all own data, then delete the account", async ({ page }) => {
  const email = await register(page);
  await page.goto("/settings");
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Download my data" }).click(),
  ]);
  expect(file.suggestedFilename()).toBe("gradeorsell-data.zip");
  expect(await file.failure()).toBeNull();

  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page.getByLabel("Your password")).toBeVisible();
  await expectAccessible(page);
  await page.getByLabel("Your password").fill("wrong password");
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByText("The current password is wrong.")).toBeVisible();
  await page.getByLabel("Your password").fill(password);
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL("/login");

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is wrong.")).toBeVisible();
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

test("see where alerts can go, and follow links from emails", async ({ page }) => {
  await register(page);
  await page.goto("/alerts");
  await page.getByRole("button", { name: "Notification rules" }).click();
  await page.getByLabel("Hour of the daily summary").selectOption("7");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await page.getByRole("main").getByRole("link", { name: "Daily summary" }).click();
  await expect(page.getByText("No summary yet")).toBeVisible();
  await expectAccessible(page);
  await page.goto("/alerts");
  await page.getByRole("link", { name: "Get them on your phone or by email" }).click();
  const ways = page.getByRole("region", { name: "Notifications" });
  // The browser of these tests blocks notifications, and nothing can allow them.
  await expect(ways.getByText("Notifications from this site are blocked.")).toBeVisible();
  // This server has neither a bot nor a mail server.
  await expect(ways.getByText("Not set up on this server yet.")).toHaveCount(2);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Signed in or not, a link from an email opens.
  await page.goto("/confirm-email#made-up");
  await page.getByRole("button", { name: "Confirm my email" }).click();
  await expect(page.getByText("This link was used already or is too old.")).toBeVisible();
  await expectAccessible(page);
  await page.goto("/reset-password");
  await expect(page.getByText("This link is not complete.")).toBeVisible();
  await page.goto("/login#made-up");
  await page.goto("/reset-password#made-up");
  await page.getByLabel("New password").fill("a brand new password");
  await page.getByRole("button", { name: "Save the password" }).click();
  await expect(page.getByText("This link was used already or is too old.")).toBeVisible();
  await expectAccessible(page);
});

test("fill in what cards cost, one by one and several bought together", async ({ page }) => {
  await register(page);
  await page.evaluate(async () => {
    const send = (path: string, body: object) =>
      fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }).then((response) => response.json());
    const { id } = await send("/collections", { name: "Binder" });
    const card = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    for (const [number, name, quantity] of [
      ["T1-001", "Test Captain", 2],
      ["T1-002", "Test Cook", 1],
      ["T1-003", "Test Pirate", 3],
    ] as const) {
      await send("/cards", {
        card: { ...card, number, name },
        copy_info: { collection_id: id },
        quantity,
      });
    }
  });
  await openPage(page, "Purchase prices");
  await expect(page.getByText("0 of 6")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Enter saves and goes on.
  const captain = page.getByLabel("Price paid for each copy of Test Captain T1-001");
  const cook = page.getByLabel("Price paid for Test Cook T1-002");
  await captain.fill("4,5");
  await captain.press("Enter");
  await expect(cook).toBeFocused();
  await expect(page.getByText("2 of 6")).toBeVisible();
  await cook.fill("a lot");
  await cook.press("Enter");
  await expect(page.getByText("Enter an amount, such as 12.50.")).toBeVisible();
  // An empty field takes the price back.
  await captain.fill("");
  await captain.blur();
  await expect(page.getByText("0 of 6")).toBeVisible();
  await captain.fill("4.50");
  await captain.blur();
  await expect(page.getByText("2 of 6")).toBeVisible();

  await page.getByLabel("Select Test Cook T1-002").check();
  await page.getByLabel("Select Test Pirate T1-003").check();
  await page.getByRole("button", { name: "Bought together" }).click();
  const dialog = page.getByRole("dialog", { name: "4 items bought together" });
  // No price source is on in this environment.
  await expect(dialog.getByText("4 items have no known value")).toBeVisible();
  await dialog.getByRole("button", { name: "Divide equally" }).click();
  await dialog.getByLabel("Total paid").fill("1,000");
  await expect(dialog.getByText("Each gets $250.00")).toBeVisible();
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Save for 4 items" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Every item has a purchase price.")).toBeVisible();
  const latest = page.getByRole("region", { name: "Bought together" });
  await expect(latest.getByText("$1,000.00 for 4 items")).toBeVisible();

  await page.goto("/cards?q=cook");
  await page.getByRole("link", { name: /Test Cook/ }).click();
  await expect(page.getByText("Part of $1,000.00 for 4 items")).toBeVisible();

  await page.goto("/purchase-prices");
  await latest.getByRole("button", { name: "Undo" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("2 of 6")).toBeVisible();
  await expect(cook).toHaveValue("");
});

test("change many cards at once, see them as pictures and keep the filters", async ({ page }) => {
  await register(page);
  await page.evaluate(async () => {
    const send = (path: string, body: object) =>
      fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }).then((response) => response.json());
    const { id } = await send("/collections", { name: "Binder" });
    const card = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    await send("/cards", {
      card: { ...card, number: "T1-001", name: "Test Pirate" },
      copy_info: { collection_id: id },
      quantity: 60,
    });
  });
  await page.goto("/cards");
  await page.getByLabel("Select all on this page").check();
  await page.getByRole("button", { name: "Select all 60" }).click();
  await expect(page.getByText("60 selected")).toBeVisible();
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Edit 60 cards" });
  await dialog.getByLabel("Condition").selectOption("near_mint");
  await dialog.getByLabel("Price").fill("4,5");
  await dialog.getByLabel("Currency").selectOption("USD");
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Change 60 cards" }).click();
  await expect(dialog).toBeHidden();
  // Narrow screens leave the column of the cost out.
  if ((page.viewportSize()?.width ?? 0) >= 1280) {
    await expect(page.getByRole("cell", { name: "$4.50" }).first()).toBeVisible();
  }

  await page.getByRole("button", { name: "Grid" }).click();
  await expect(page).toHaveURL(/view=grid/);
  await openFilters(page);
  await page.getByLabel("Type").selectOption("raw");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Save these filters" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Raw pictures");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.goto("/cards");
  await page.getByRole("button", { name: "Raw pictures", exact: true }).click();
  await expect(page).toHaveURL(/state=raw&view=grid/);
  await expect(page.getByRole("button", { name: "Raw pictures", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.getByRole("button", { name: /Delete the filters/ }).click();
  await expect(page.getByRole("button", { name: "Save these filters" })).toBeVisible();

  await page.goto("/");
  const attention = page.getByRole("region", { name: "Needs attention" });
  await expectAccessible(page);
  await attention.getByRole("link", { name: /card lacks a graded price/ }).click();
  await expect(page).toHaveURL("/graded-prices?state=unknown");
});

test("show what each product looks like", async ({ page }) => {
  await register(page);
  await page.evaluate(async () => {
    const send = (path: string, body: object) =>
      fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }).then((response) => response.json());
    const { id } = await send("/collections", { name: "Binder" });
    await send("/cards", {
      card: { game: "one-piece", language: "en", set_code: "T1", number: "T1-1", name: "Pirate" },
      copy_info: { collection_id: id },
    });
  });
  // No price source is on in this test, so its answer and its pictures are made up here.
  const place = "https://tcgplayer-cdn.tcgplayer.com/product/";
  const picture = {
    small_url: `${place}1_200w.jpg`,
    large_url: `${place}1_in_1000x1000.jpg`,
    similar_url: `${place}2_200w.jpg`,
  };
  await page.route(/\/api\/v1\/cards(\/[\da-f-]{36})?(\?|$)/, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    for (const card of body.items ?? [body]) card.picture = { ...picture, likeness: "same" };
    await route.fulfill({ response, json: body });
  });
  let referer: string | undefined;
  await page.route(`${place}**`, (route) => {
    referer ??= route.request().headers().referer;
    // The source lists pictures that it does not have.
    if (route.request().url() !== picture.similar_url) return route.fulfill({ status: 403 });
    return route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="63" height="88"/>',
    });
  });
  const isLoaded = (image: Element) => (image as HTMLImageElement).naturalWidth > 0;

  await page.goto("/cards");
  const row = page.getByRole("row", { name: /Pirate/ });
  await expect(row).toContainText("Similar version");
  await expect.poll(() => row.locator("img").evaluate(isLoaded)).toBe(true);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await row.getByRole("link", { name: "Pirate" }).click();
  const shown = page.getByRole("main").locator(`img[src="${picture.similar_url}"]`);
  await expect.poll(() => shown.evaluate(isLoaded)).toBe(true);
  await expect(page.getByText("The picture shows a similar version")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  expect(referer).toBeUndefined();
});

test("see at once which cards are worth grading", async ({ page }) => {
  // It goes through six pages, which takes a slow computer more than the usual half minute.
  test.setTimeout(60_000);
  await register(page);
  await page.evaluate(async () => {
    const send = async (path: string, body: object) => {
      const response = await fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      });
      return response.json();
    };
    const { id } = await send("/collections", { name: "Binder" });
    const card = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    const sold_on = new Date().toISOString().slice(0, 10);
    const five = (amount: string, grade?: string) =>
      [1, 2, 3, 4, 5].map(() => ({
        sold_on,
        amount,
        currency: "USD",
        ...(grade ? { grading_company: "PSA", grade } : { condition: "near_mint" }),
      }));
    for (const [number, name, raw, nine, ten] of [
      ["T1-001", "Test Pirate", "300", undefined, undefined],
      ["T1-002", "Test Navigator", "100", "90", "410"],
      ["T1-003", "Test Cook", "100", "70", "110"],
    ]) {
      const [owned] = await send("/cards", {
        card: { ...card, number, name },
        copy_info: { collection_id: id },
        quantity: 1,
      });
      await send(`/cards/${owned}/sales/several`, {
        sales: [...five(raw!), ...(nine ? five(nine, "9") : []), ...(ten ? five(ten, "10") : [])],
      });
    }
  });
  // The old address still works.
  await page.goto("/price-checks");
  await expect(page).toHaveURL("/graded-prices");
  const prices = page.getByRole("main");
  await expect(prices.getByText("Prices are known for 2 of 3 cards.")).toBeVisible();
  await page.getByRole("button", { name: "Usual costs" }).click();
  const costs = page.getByRole("dialog", { name: "Usual costs" });
  await costs.getByText("PSA price list").click();
  await expect(costs.getByRole("row", { name: /Super Express/ })).toContainText("$349.00");
  await expect(costs.getByRole("link", { name: "the company's page" })).toBeVisible();
  await expectAccessible(page);
  await costs.getByLabel("Grading fee").fill("30");
  await costs.getByLabel("Sending to the company").fill("");
  await costs.getByLabel("Shipping back").fill("");
  await costs.getByLabel("Selling fees, %").fill("");
  await costs.getByLabel("Cost per sale").fill("");
  await costs.getByRole("button", { name: "Save changes" }).click();

  const row = (name: string) => prices.getByRole("listitem").filter({ hasText: name });
  const navigator = row("Test Navigator");
  await expect(navigator).toContainText("Pays at PSA 10");
  await expect(navigator).toContainText("$410.00");
  await expect(navigator).toContainText("+$280.00");
  await expect(navigator).toContainText("5 sales");
  await expect(row("Test Cook")).toContainText("Does not pay");
  await page.goto("/worth-grading");
  const waiting = page.getByRole("region", { name: /Pays at PSA 10, percentages/ });
  await expect(waiting.getByRole("listitem")).toHaveCount(1);
  await expect(waiting).toContainText("Test Navigator");
  await expect(waiting).toContainText("Pays from this chance of a 1013%");
  await expect(page.getByRole("main")).not.toContainText("Test Cook");
  await expectAccessible(page);

  // What does not pay to grade is on the other list, with what a sale leaves.
  await page.goto("/worth-selling");
  const sell = page
    .getByRole("listitem")
    .filter({ has: page.getByRole("link", { name: /Test Cook/ }) });
  await expect(sell).toContainText("After fees$100.00");
  await expect(sell).toContainText("Grading does not pay");
  await expect(page.getByRole("main")).not.toContainText("Test Navigator");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  // Its offer for eBay is ready to copy, and says nothing about a condition nobody recorded.
  await sell.getByRole("button", { name: /^Prepare listing/ }).click();
  const offer = page.getByRole("dialog", { name: "eBay listing" });
  await expect(offer).toContainText("Card: Test Cook");
  await expect(offer).toContainText("Not recorded");
  await expect(offer).not.toContainText("Condition: ");
  await expect(offer.getByRole("button", { name: "Copy Title" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.keyboard.press("Escape");

  // Which cards could be bought comes from outside sources, so the answers are made up here.
  const price = { value: "300", sales: 10, is_sure: true };
  await page.route("**/api/v1/worth-buying?*", async (route) => {
    const answer = await (await route.fetch()).json();
    const item = {
      id: "0",
      name: "Test Bargain",
      version: "Alternate Art",
      number: "T9-001",
      set_name: "Test set",
      game: "one-piece",
      language: "en",
      rarity: "SR",
      finish: "Foil",
      picture_url: "https://tcgplayer-cdn.tcgplayer.com/product/1_200w.jpg",
      large_picture_url: "https://tcgplayer-cdn.tcgplayer.com/product/1_in_1000x1000.jpg",
      url: "https://example.com",
      graded_url: "https://example.com",
      owned: 0,
      caution: null,
      price: "50",
      is_price_sound: true,
      most: "67.64",
      most_dollars: "67.64",
      paid: "90",
      gain: "2",
      average: {
        profit: "44.55",
        rate: "0.495",
        if_nine: "-67.5",
        if_lower: "-67.5",
        chance: "0.3",
        ten_rate: "0.5",
        needed: "0.2",
        cushion: "0.5",
      },
      ten: price,
      nine: null,
      if_ten: "180",
      graded: 100,
      quarter: 40,
      growth: null,
      released_on: null,
      checked_at: "2026-01-01T00:00:00Z",
    };
    // It brings 200%, so it is gone at more than that.
    const query = new URL(route.request().url()).searchParams;
    const items =
      Number(query.get("least_gain")) <= 2 && query.get("game") !== "pokemon"
        ? [
            item,
            { ...item, id: "1", name: "Test Flood", caution: "flood", growth: "0.2" },
            { ...item, id: "2", name: "Test Guess", caution: "estimate", average: null },
          ]
        : [];
    const progress = { ...answer.progress, sets: 1, checked: 1 };
    await route.fulfill({
      json: {
        ...answer,
        is_on: true,
        has_offers: true,
        items,
        total: items.length,
        // Three of One Piece at 200%, and one of Pokémon at 50%.
        spread: {
          "one-piece": answer.scale.map((_: string, step: number) => (step === 6 ? 3 : 0)),
          pokemon: answer.scale.map((_: string, step: number) => (step === 0 ? 1 : 0)),
        },
        progress,
      },
    });
  });
  const asked = {
    kind: "asking",
    title: "Test Bargain T9-001 alt art",
    url: "https://example.com/offer",
    picture_url: "",
    amount: "60",
    currency: "USD",
    country: "US",
    at: null,
    is_exact: true,
    doubts: [],
  };
  await page.route("**/api/v1/worth-buying/*/offers?grade=raw", (route) =>
    route.fulfill({
      json: [
        asked,
        { ...asked, title: "Test Bargain T9-001", is_exact: false, doubts: ["version"] },
      ],
    }),
  );
  await page.goto("/worth-buying");
  const scale = page.getByRole("slider", { name: "Profit with a PSA 10" });
  // The list comes from the browser, so from then on the page also hears the slider.
  await expect(page.getByRole("main")).toContainText("Test Bargain");
  // Nobody graded anything for this user yet, and the page says so.
  await expect(page.getByLabel("Chance of a 10")).toHaveValue("");
  await expect(page.getByRole("main")).toContainText("once there are 20. So far there are none.");
  // The count says what is left before the list does.
  await expect(page.getByRole("main")).toContainText("4 of 4 cards");
  const games = page.getByRole("group", { name: "Franchise" });
  await games.getByRole("button", { name: "Pokémon" }).click();
  await expect(page).toHaveURL(/game=pokemon/);
  await expect(page.getByRole("main")).toContainText("No card brings this much.");
  await games.getByRole("button", { name: "One Piece" }).click();
  await expect(page.getByRole("main")).toContainText("3 of 3 cards");
  await expect(
    page.getByRole("listitem").filter({ hasText: "Test Bargain" }).getByText("One Piece"),
  ).toBeVisible();
  await games.getByRole("button", { name: "All" }).click();
  await scale.fill("225");
  await expect(page.getByRole("main")).toContainText("0 of 4 cards");
  await expect(page.getByRole("main")).toContainText("No card brings this much.");
  await expect(page).toHaveURL(/gain=225/);
  await expectAccessible(page);
  await scale.fill("200");
  await expect(page.getByRole("main")).toContainText("ordered from 200% upwards");
  await expect(page.getByRole("main")).toContainText("Supply is growing fast");
  await expect(page.getByRole("main")).toContainText("copies came lately is not known");
  await expect(page.getByRole("main")).toContainText("Its sales are still to be checked.");
  const bargain = page.getByRole("listitem").filter({ hasText: "Test Bargain" });
  await expect(bargain).toContainText("Pay up to$67.64");
  await expect(bargain.getByRole("link", { name: "Find on eBay" })).toHaveAttribute(
    "href",
    /_udhi=67/,
  );
  if (test.info().project.name === "desktop") {
    const size = page.viewportSize();
    // With the menu open, which takes a part of the window.
    for (const width of [1024, 1280, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      const name = await bargain.getByRole("paragraph").first().boundingBox();
      expect(name?.width, `the name at ${width}`).toBeGreaterThan(140);
    }
    if (size) await page.setViewportSize(size);
  }
  await bargain.getByRole("button", { name: "On eBay now" }).click();
  const offers = bargain.getByRole("region", { name: "On eBay now" });
  await expect(offers).toContainText("up to your highest price");
  // Another version is not taken for this one.
  await expect(offers.getByRole("listitem")).toHaveCount(1);
  await offers.getByRole("button", { name: "1 more that may be another version" }).click();
  await expect(offers).toContainText("Check: the title does not say which version");
  await bargain.getByRole("button", { name: "Enlarge the picture of Test Bargain" }).click();
  await expect(page.getByRole("dialog", { name: "Test Bargain" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.goto("/graded-prices");
  await expect(row("Test Pirate")).toContainText("PSA 10 has to sell for more than $330.00.");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // The collection as pictures shows the same three prices on every card.
  await page.goto("/cards?view=grid");
  const tile = row("Test Navigator").first();
  await expect(tile).toContainText("RAW");
  await expect(tile).toContainText("PSA 10$410.00");
  await expect(tile).toContainText("+215%");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Three sales are too few to rely on, so this profit only shows when it is asked for.
  await page.evaluate(async () => {
    const send = async (path: string, body: object) => {
      const response = await fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      });
      return response.json();
    };
    const [{ id }] = await (await fetch("/api/v1/collections")).json();
    const printing = { set_code: "T1", set_name: "Test Set", number: "T1-004" };
    const [owned] = await send("/cards", {
      card: { game: "one-piece", language: "en", ...printing, name: "Test Gunner" },
      copy_info: { collection_id: id },
      quantity: 1,
    });
    const sale = { sold_on: new Date().toISOString().slice(0, 10), currency: "USD" };
    const raw = { ...sale, amount: "100", condition: "near_mint" };
    const ten = { ...sale, amount: "400", grading_company: "PSA", grade: "10" };
    await send(`/cards/${owned}/sales/several`, {
      sales: [raw, raw, raw, raw, raw, ten, ten, ten],
    });
  });

  // The collection keeps only what reaches the profit that was asked for.
  await page.goto("/cards");
  await openFilters(page);
  await page.getByRole("button", { name: "Profit at PSA 9 or 10" }).click();
  const profit = page.getByRole("dialog");
  await profit.getByRole("group", { name: "PSA 10" }).getByRole("button", { name: "100%" }).click();
  await expectAccessible(page);
  await profit.getByRole("button", { name: "Show cards" }).click();
  await expect(page).toHaveURL("/cards?ten=100");
  await expect(page.getByRole("status").filter({ hasText: "1 item" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Test Navigator" })).toBeVisible();
  await expect(page.getByText("+215%").filter({ visible: true })).toBeVisible();
  await expect(page.getByText("1 more item reaches this profit")).toBeVisible();
  await page.getByRole("button", { name: "Show them too" }).click();
  const doubtful = page.getByRole("row").filter({ hasText: "Test Gunner" });
  await expect(doubtful.getByText("Unreliable price").filter({ visible: true })).toBeVisible();
  await expect(page).toHaveURL("/cards?ten=100&unsure=yes");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Hide them" }).click();
  await expect(doubtful).toBeHidden();
  await page.getByRole("button", { name: "PSA 10 from 100%" }).click();
  await profit.getByLabel("Profit at PSA 9, at least %").fill("0");
  await profit.getByRole("button", { name: "Show cards" }).click();
  await expect(page.getByText("No card matches these filters.")).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Look at PSA 10 only" }).click();
  await expect(page).toHaveURL("/cards?ten=100");
  await expect(page.getByRole("link", { name: "Test Navigator" })).toBeVisible();
  await page.goto("/graded-prices");

  // The filters are drawn before they work. The cards come only once the page does.
  await expect(prices.getByRole("listitem").first()).toBeVisible();
  await openFilters(page);
  await prices.getByLabel("Show", { exact: true }).selectOption("pays");
  await expect(prices.getByRole("listitem")).toHaveCount(1);
  await expect(page).toHaveURL("/graded-prices?state=pays");
  await prices.getByLabel("Show", { exact: true }).selectOption("");
  await prices.getByRole("searchbox").fill("cook");
  await page.keyboard.press("Enter");
  await expect(prices.getByRole("listitem")).toHaveCount(1);
  await row("Test Cook").getByRole("link").click();
  await expect(page.getByRole("heading", { name: "Test Cook" })).toBeVisible();
  const cook = page.getByRole("region", { name: "Market valuation" });
  await expect(cook.getByRole("row", { name: /Estimated value/ })).toContainText("$70.00");
  // 70 is 60 less than the 130 that selling RAW and grading come to.
  const versus = cook.getByRole("row", { name: /Versus selling RAW/ });
  await expect(versus).toContainText("-46%");
  await expect(versus).toContainText("-$60.00");
  await expect(versus).toContainText("-15%");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("sell a card, see what it earned, and take it back", async ({ page }) => {
  await register(page);
  await page.goto("/");
  await page.evaluate(async () => {
    const send = async (path: string, body: unknown) =>
      (
        await fetch(`/api/v1${path}`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        })
      ).json();
    const { id } = await send("/collections", { name: "Box" });
    await send("/cards", {
      card: {
        game: "one-piece",
        language: "en",
        set_code: "T1",
        set_name: "Test Set",
        number: "T1-001",
        name: "Test Pirate",
      },
      copy_info: { collection_id: id, price: "20", currency: "USD" },
      quantity: 2,
    });
  });
  await page.goto("/cards");
  await page.getByRole("checkbox", { name: "Select 2 copies of Test Pirate" }).check();
  await page.getByRole("button", { name: "Sold" }).click();
  await expectAccessible(page);
  const form = page.getByRole("dialog");
  await form.getByLabel("Price").fill("100");
  await form.getByLabel("Fees and shipping").fill("13");
  await form.getByLabel("Date sold").fill("2026-12-01");
  await form.getByRole("button", { name: "Save the sale" }).click();
  await expect(page.getByText("No cards yet")).toBeVisible();

  await openPage(page, "Sold");
  await expect(page.getByText("+$134.00")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page
    .getByRole("link", { name: /Test Pirate/ })
    .first()
    .click();
  const sale = page.getByRole("region", { name: /Sold on/ });
  await expect(sale.getByText("+$67.00")).toBeVisible();
  await expectAccessible(page);
  await sale.getByRole("button", { name: "It was not sold" }).click();
  await expect(sale).toBeHidden();
  await expect(page.getByRole("button", { name: "Sold" })).toBeVisible();
  await page.goto("/");
  await expect(page.getByRole("link", { name: "1 card sold" })).toBeVisible();
});

test("follow the first steps and see equal copies as one line", async ({ page }) => {
  await register(page);
  await expect(page.getByRole("link", { name: "Import a spreadsheet" })).toBeVisible();
  await expectAccessible(page);
  await page.evaluate(async () => {
    const send = (path: string, body: object) =>
      fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }).then((response) => response.json());
    const { id } = await send("/collections", { name: "Binder" });
    const card = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    await send("/cards", {
      card: { ...card, number: "T1-001", name: "Test Pirate" },
      copy_info: { collection_id: id },
      quantity: 3,
    });
  });
  await page.reload();
  const steps = page.getByRole("region", { name: "Get to your first recommendation" });
  await expect(steps.getByText("Add your cards (done)")).toBeVisible();
  await expectAccessible(page);
  await steps.getByRole("link", { name: "See the prices" }).click();
  await expect(page.getByText("Prices are known for 0 of 1 cards.")).toBeVisible();

  await page.goto("/cards");
  await expect(
    page.getByRole("checkbox", { name: "Select 3 copies of Test Pirate" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Test Pirate/ })).toHaveCount(1);
  await page.getByRole("button", { name: "Show 3 copies of Test Pirate" }).click();
  await page.getByRole("checkbox", { name: "Select copy 2 of Test Pirate" }).check();
  await expect(page.getByText("1 selected")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("checkbox", { name: "Select 3 copies of Test Pirate" }).check();
  await expect(page.getByText("3 selected")).toBeVisible();
});

test("follow a game: its sets, what is missing and what fits its form", async ({ page }) => {
  await register(page);
  await createBinder(page);

  // The form follows the game: the set comes with a One Piece number.
  await page.goto("/cards/new?game=one-piece");
  await page.getByLabel("Name", { exact: true }).fill("Test Pirate");
  await page.getByLabel("Card number").fill("OP99-001");
  await page.getByLabel("Card number").blur();
  await expect(page.getByLabel("Set code")).toHaveValue("OP99");
  await page.getByLabel("Set name").fill("Test Set");
  await page.getByText("More about this printing").click();
  await page.getByLabel("Rarity").fill("SEC");
  await page.getByRole("button", { name: "Add card" }).click();
  await expect(page.getByRole("link", { name: /Test Pirate/ })).toBeVisible();

  await page.goto("/");
  await page.getByRole("link", { name: /One Piece Card Game/ }).click();
  await expect(page.getByRole("heading", { name: "One Piece Card Game" })).toBeVisible();
  // No source is on in this environment, so there is no list of the set yet.
  await expect(page.getByText("1 different card")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  const card = (number: string, name: string, copies: number, amount: string | null) => ({
    number,
    name,
    rarity: copies ? "SEC" : "C",
    traits: { color: [copies ? "Red" : "Blue"], type: ["Character"] },
    copies,
    card_id: null,
    printings: [
      { name: "", finish: "Foil", amount, currency: "USD", url: "https://example.com/1", copies },
    ],
  });
  const set = { name: "Test Set", code: "OP99", language: "en", released_on: "2026-01-02" };
  await page.route("**/api/v1/checklists/sets?*", (route) =>
    route.fulfill({ json: [{ ...set, cards: 3, have: 1, copies: 1 }] }),
  );
  await page.route("**/api/v1/checklists/set?*", (route) =>
    route.fulfill({
      json: {
        ...set,
        cards: [
          card("OP99-001", "Test Pirate", 1, "50"),
          card("OP99-002", "Test Sailor", 0, "2.5"),
          card("OP99-003", "Test Cook", 0, null),
        ],
      },
    }),
  );
  await page.reload();
  await page.getByRole("link", { name: /Test Set.*1 of 3 cards/ }).click();
  await expect(page.getByText("$2.50", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("1 missing card has no estimate.")).toBeVisible();
  await openFilters(page);
  await page.getByLabel("Show").selectOption("Missing");
  await page.getByLabel("Color").selectOption("Blue");
  await expect(page.getByText("2 cards", { exact: true })).toBeVisible();
  await expect(page.getByText("Test Pirate")).toBeHidden();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // As a binder at first, and as rows with every printing.
  await expect(page.getByRole("link", { name: /Missing, Add.*Test Sailor/ })).toBeVisible();
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await expectAccessible(page);
  await page.getByRole("link", { name: /Add.*Test Sailor/ }).click();
  await expect(page.getByLabel("Card number")).toHaveValue("OP99-002");
  await expect(page.getByLabel("Set name")).toHaveValue("Test Set");
  await page.getByRole("button", { name: "Add card" }).click();

  // Only a chosen game has its own filters.
  await page.goto("/cards");
  await openFilters(page);
  await expect(page.getByLabel("Rarity")).toBeHidden();
  await page.getByLabel("Franchise").selectOption("One Piece Card Game");
  await page.getByLabel("Rarity").selectOption("SEC (Secret Rare)");
  await expect(page).toHaveURL(/rarity=SEC/);
  await expect(page.getByRole("link", { name: /Test Pirate/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Test Sailor/ })).toBeHidden();
});

test("choose how often prices are checked", async ({ page }) => {
  await register(page);
  await createBinder(page);
  let every = 1;
  let isStarted = false;
  // Only an administrator of an installation with a source sees all of it.
  await page.route("**/api/v1/price-updates", async (route) => {
    const request = route.request();
    if (request.method() === "POST") {
      isStarted = true;
      return route.fulfill({ status: 202, json: null });
    }
    if (request.method() === "PUT") every = request.postDataJSON().every_hours;
    return route.fulfill({
      json: {
        is_on: true,
        every_hours: every,
        last: new Date(Date.now() - 20 * 60_000).toISOString(),
        next: new Date(Date.now() + every * 3_600_000).toISOString(),
        can_change: true,
      },
    });
  });
  await page.goto("/");
  const updates = page.getByRole("region", { name: "Market data updates" });
  await expect(updates).toContainText("Last checked 20 minutes ago.");
  await updates.getByLabel("How often").selectOption("Every 6 hours");
  await expect(updates.getByLabel("How often")).toHaveValue("6");
  // The choice is shown before the server has it.
  await expect.poll(() => every).toBe(6);
  await updates.getByRole("button", { name: "Check now" }).click();
  await expect(updates.getByRole("status")).toContainText("Checking.");
  expect(isStarted).toBe(true);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("read the market of a card: raw, graded and how many were graded", async ({ page }) => {
  await register(page);
  const id = await page.evaluate(async () => {
    const send = async (path: string, body: object) => {
      const response = await fetch(`/api/v1${path}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      });
      return response.json();
    };
    const collection = await send("/collections", { name: "Binder" });
    const [owned] = await send("/cards", {
      card: {
        game: "one-piece",
        language: "en",
        set_code: "T1",
        set_name: "Test Set",
        number: "T1-001",
        name: "Test Captain",
      },
      copy_info: { collection_id: collection.id },
      quantity: 1,
    });
    const sold_on = new Date().toISOString().slice(0, 10);
    await send(`/cards/${owned}/sales/several`, {
      sales: [
        ["10", "400"],
        ["10", "410"],
        ["10", "420"],
        ["9", "90"],
      ].map(([grade, amount]) => ({
        sold_on,
        amount,
        currency: "USD",
        grading_company: "PSA",
        grade,
      })),
    });
    return owned;
  });
  await page.goto(`/cards/${id}`);
  const market = page.getByRole("region", { name: "Market" });
  await expect(market.getByText("There is no price for this printing yet.")).toBeVisible();

  await market.getByRole("button", { name: "Graded" }).click();
  await expect(
    market.getByRole("img", { name: "Sales of PSA 10 and PSA 9, between $90.00 and $420.00" }),
  ).toBeVisible();
  await expect(market.getByRole("row", { name: /Price/ })).toContainText("$410.00");
  await market.getByRole("button", { name: "1M: One month" }).click();
  await expect(market.getByRole("link", { name: "Sold on eBay PSA 10" })).toHaveAttribute(
    "href",
    /ebay\.com.*LH_Sold=1/,
  );
  await expectAccessible(page);

  await market.getByRole("button", { name: "Population", exact: true }).click();
  // Nobody has read the counts, which is not the same as zero.
  await expect(market.getByText("have not been read yet")).toBeVisible();
  await expect(market.getByRole("row", { name: /Population/ })).toContainText("Insufficient data");
  await expectAccessible(page);
});
