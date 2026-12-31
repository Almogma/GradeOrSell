import { readdirSync } from "node:fs";
import { join } from "node:path";
import type { Filled } from "./untidy-collection";

/** What the addresses of some pages need. */
type Known = Filled & { importPage: string };

/**
 * Every page of the application behind the sign-in, by its place in `src/app`. A new page has to
 * be added here, which a test checks, and is then opened by all tests of pages.spec.ts.
 */
export const appPages: Record<string, (known: Known) => string> = {
  "": () => "/",
  alerts: () => "/alerts",
  assistant: () => "/assistant",
  cards: () => "/cards",
  "cards/[id]": ({ main }) => `/cards/${main}`,
  "cards/new": () => "/cards/new",
  "daily-summary": () => "/daily-summary",
  "games/[slug]": () => "/games/one-piece",
  "games/[slug]/set": () => "/games/one-piece/set?language=en&name=Test+Set",
  "graded-prices": () => "/graded-prices",
  "graded-sales": () => "/graded-sales",
  import: () => "/import",
  "import/[id]": ({ importPage }) => importPage,
  "import/sales": () => "/import/sales",
  opportunities: () => "/opportunities",
  "opportunities/compare": ({ main, doubtful }) =>
    `/opportunities/compare?card=${main}&card=${doubtful}`,
  "price-checks": () => "/price-checks",
  "market-intelligence": () => "/market-intelligence",
  "market-intelligence/health": () => "/market-intelligence/health",
  "market-intelligence/shadow": () => "/market-intelligence/shadow",
  watchlist: () => "/watchlist",
  "purchase-prices": () => "/purchase-prices",
  scan: () => "/scan",
  "scan/grades": () => "/scan/grades",
  settings: () => "/settings",
  sold: () => "/sold",
  submissions: () => "/submissions",
  "submissions/[id]": ({ submission }) => `/submissions/${submission}`,
  "submissions/import": () => "/submissions/import",
  "worth-buying": () => "/worth-buying",
  "worth-grading": () => "/worth-grading",
  "worth-selling": () => "/worth-selling",
};

/** The same page with other contents. */
export const alsoOpened: ((known: Known) => string)[] = [
  () => "/cards?view=grid",
  ({ doubtful }) => `/cards/${doubtful}`,
  ({ graded }) => `/cards/${graded}`,
  ({ sold }) => `/cards/${sold}`,
];

export const everyAddress = (known: Known): string[] =>
  [...Object.values(appPages), ...alsoOpened].map((address) => address(known));

/** These need an administrator, a question to the assistant, a card with a price, or someone who is not signed in. */
export const otherPages = [
  "(app)/admin",
  "(app)/assistant/[id]",
  "(app)/market-intelligence/[id]",
  "(auth)/forgot-password",
  "(auth)/login",
  "(auth)/register",
  "(links)/confirm-email",
  "(links)/reset-password",
];

/** Every page there is, by its place in `src/app`. */
export function pagesOnDisk(): string[] {
  const root = join(__dirname, "../src/app");
  return readdirSync(root, { recursive: true, encoding: "utf8" })
    .map((file) => file.replaceAll("\\", "/"))
    .filter((file) => file.endsWith("page.tsx"))
    .map((file) => file.replace(/\/?page\.tsx$/, ""))
    .sort();
}
