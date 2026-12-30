import { describe, expect, it } from "vitest";
import { offerSearchUrl, soldSearchUrl } from "./ebay";

const card = {
  kind: "card",
  name: "Monkey.D.Luffy (Alternate Art)",
  number: "OP01-003",
  set_name: "Romance Dawn",
  language: "en",
} as const;
const searched = (...args: Parameters<typeof soldSearchUrl>) =>
  new URL(soldSearchUrl(...args)).searchParams.get("_nkw");

describe("the search for sold items", () => {
  it("names the printing and the grade, and asks only for sold items", () => {
    const url = new URL(soldSearchUrl(card, { company: "PSA", grade: "10" }));
    expect(url.origin).toBe("https://www.ebay.com");
    expect(url.searchParams.get("_nkw")).toBe('Monkey D Luffy OP01-003 "PSA 10"');
    expect(url.searchParams.get("LH_Sold")).toBe("1");
    expect(url.searchParams.get("LH_Complete")).toBe("1");
  });

  it("leaves graded cards out when looking for ungraded ones", () => {
    expect(searched(card, null)).toBe("Monkey D Luffy OP01-003 -PSA -BGS -CGC -SGC");
  });

  it("names the version in any of the words that sellers have for it", () => {
    expect(searched({ ...card, version_words: ["TR", "treasure"] }, null)).toBe(
      "Monkey D Luffy OP01-003 (TR,treasure) -PSA -BGS -CGC -SGC",
    );
  });

  it("says when the card is Japanese", () => {
    expect(searched({ ...card, language: "ja" }, { company: "PSA", grade: "9" })).toBe(
      'Monkey D Luffy OP01-003 Japanese "PSA 9"',
    );
  });

  it("looks for a sealed product by its set", () => {
    const box = { ...card, kind: "sealed", name: "Booster Box", number: "" } as const;
    expect(searched(box, null)).toBe("Booster Box Romance Dawn");
  });
});

describe("the search for copies on sale", () => {
  it("asks for ungraded ones up to the price", () => {
    const { searchParams } = new URL(offerSearchUrl(card, 41.9));
    expect(searchParams.get("_nkw")).toBe("Monkey D Luffy OP01-003 -PSA -BGS -CGC -SGC");
    expect(searchParams.get("_udhi")).toBe("41");
    expect(searchParams.has("LH_Sold")).toBe(false);
  });
});
