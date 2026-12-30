import { expect, type Page } from "@playwright/test";
import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

/** Asks the real API as the user of this page. */
export async function send<T = unknown>(
  page: Page,
  method: "GET" | "POST" | "PUT" | "PATCH",
  path: string,
  body?: object,
): Promise<T> {
  const answer = await page.evaluate(
    async ([method, path, body]) => {
      const response = await fetch(`/api/v1${path}`, {
        method,
        headers: { "content-type": "application/json" },
        body,
      });
      return { ok: response.ok, status: response.status, text: await response.text() };
    },
    [method, path, body && JSON.stringify(body)] as const,
  );
  expect(answer.ok, `${method} ${path}: ${answer.status} ${answer.text}`).toBe(true);
  return (answer.text ? JSON.parse(answer.text) : null) as T;
}

const longName = "Monkey.D.Luffy & The \"Straw Hats\" <100%> 'Super' Alternate Art Special Card";

/**
 * Not tidy, like the collection of a person: several games and currencies, prices with many
 * decimals, long and Hebrew names, boxes, graded copies, and cards of which little is known.
 * All of it is invented.
 */
export async function fillUntidily(page: Page) {
  const { id: collection_id } = await send<Schemas["CollectionOut"]>(page, "POST", "/collections", {
    name: "Main 100% _mine_",
  });
  await send(page, "POST", "/collections", { name: "קופסה" });
  await send<Schemas["UsualCosts"]>(page, "PUT", "/grading-costs", {
    currency: "USD",
    grading_fee: "24.9999",
    selling_rate: "0.1325",
  });

  const add = async (
    card: Partial<Schemas["CardInfo"]>,
    copy: Partial<Schemas["CopyInfo"]> = {},
    quantity = 1,
  ) => {
    const base = { game: "one-piece", language: "en", set_code: "T1", set_name: "Test Set" };
    const ids = await send<string[]>(page, "POST", "/cards", {
      card: { ...base, ...card },
      copy_info: { collection_id, ...copy },
      quantity,
    });
    return ids[0]!;
  };
  const day = (ago: number) => new Date(Date.now() - ago * 86_400_000).toISOString().slice(0, 10);
  const sell = (card: string, raw: string[], nine: string[], ten: string[]) => {
    const sales = (amounts: string[], of: Partial<Schemas["NewSale"]>) =>
      amounts.map((amount, ago) => ({ sold_on: day(ago + 1), currency: "USD", amount, ...of }));
    return send(page, "POST", `/cards/${card}/sales/several`, {
      sales: [
        ...sales(raw, { condition: "near_mint" }),
        ...sales(nine, { grading_company: "PSA", grade: "9" }),
        ...sales(ten, { grading_company: "PSA", grade: "10" }),
      ],
    });
  };
  // An even number of sales, so that the value in the middle needs more decimals than they have.
  const near = (value: number) =>
    [0, 0.3333, 0.6667, 1.0001, 1.5, 2.1111].map((x) => `${value + x}`);

  const main = await add({ name: longName, number: "T1-001", rarity: "SEC" }, {}, 2);
  await sell(main, near(100), near(95), near(480));
  const cheap = await add({ name: "Test Cook", number: "T1-002", rarity: "R" });
  await sell(cheap, near(80), near(60), near(90));
  const doubtful = await add({ name: "נאמי", number: "T1-003", artwork: "Manga" });
  await sell(doubtful, near(3000), [], ["9999.9999", "12000", "11"]);
  await sell(await add({ name: "Penny", number: "T1-004" }), near(0.0001), [], near(0.05));
  await add({ name: "Nothing is known of this one", set_code: "", number: "" });
  await add({ name: "Zoro", number: "T1-007", language: "ja", set_name: "ロマンスドーン" });
  await add({ name: "Pikachu", number: "58/102", game: "pokemon", set_name: "Base", set_code: "" });
  await add({ name: "Naruto", number: "NR-SSR-001", game: "naruto-kayou", language: "zh-Hans" });
  await add({ name: "Booster Box", kind: "sealed" }, { price: "1234567.8901", currency: "JPY" }, 3);
  const graded = await add(
    { name: "Test Captain", number: "T1-005" },
    {
      grading_company: "PSA",
      grade: "10",
      certification_number: "12345678",
      price: "33.3333",
      currency: "ILS",
      acquired_on: "2021-02-28",
    },
  );
  await sell(graded, near(10), near(20), near(66));
  const sold = await add({ name: "Sold card", number: "T1-006" }, { price: "3", currency: "EUR" });
  await send(page, "POST", "/sold", {
    ids: [sold],
    sold_on: day(2),
    price: "10.0001",
    currency: "GBP",
  });
  const { submission } = await send<Schemas["SubmissionPage"]>(page, "POST", "/submissions", {
    name: "January",
    currency: "USD",
  });
  await send(page, "POST", `/submissions/${submission.id}/cards`, { ids: [main] });
  return { main, doubtful, graded, sold, submission: submission.id };
}

export type Filled = Awaited<ReturnType<typeof fillUntidily>>;

/** Leaves an import that waits for a decision. */
export async function startImport(page: Page): Promise<string> {
  await page.goto("/import");
  await page.getByLabel("Choose a file").setInputFiles({
    name: "a file with a rather long name, as downloads have (1) (2).csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      [
        "Portfolio Name,Category,Set,Product Name,Card Number,Rarity,Grade,Quantity,Average Cost Paid",
        "Main,One Piece,Test Set,New card,T1-050,R,Ungraded,2,1.2345",
        "Main,One Piece,Test Set,Test Cook,T1-002,R,Ungraded,1,0",
        "Main,One Piece,Test Set,,T1-051,R,Ungraded,1,0",
        "Main,Chess,Test Set,Queen,1,R,Ungraded,1,0",
      ].join("\n"),
    ),
  });
  await page.waitForURL(/\/import\/[\da-f-]{36}/);
  return new URL(page.url()).pathname;
}
