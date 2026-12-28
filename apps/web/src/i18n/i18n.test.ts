import { describe, expect, it } from "vitest";
import en from "@/messages/en.json";
import he from "@/messages/he.json";
import { chooseLocale } from "./config";

function flatten(value: object, prefix = ""): Map<string, string> {
  return new Map(
    Object.entries(value).flatMap(([key, item]) =>
      typeof item === "string" ? [[prefix + key, item]] : [...flatten(item, `${prefix}${key}.`)],
    ),
  );
}

describe("messages", () => {
  const english = flatten(en);
  const hebrew = flatten(he);

  it("exist in both languages", () => {
    expect([...hebrew.keys()].sort()).toEqual([...english.keys()].sort());
  });

  it("use the same placeholders", () => {
    // Both {name} and {count, plural, ...}, but not the text of a branch: =0 {Filters}.
    const argument = /(?<!(?:=\d+|zero|one|two|few|many|other)\s*)\{(\w+)(?=[,}])/g;
    const placeholders = (text = "") =>
      [...new Set([...text.matchAll(argument)].map((match) => match[1]))].sort();
    for (const [key, text] of english) {
      expect(placeholders(hebrew.get(key)), key).toEqual(placeholders(text));
    }
  });
});

describe("chooseLocale", () => {
  it("prefers the saved choice", () => {
    expect(chooseLocale("en", "he-IL")).toBe("en");
  });

  it("follows the browser's order", () => {
    expect(chooseLocale(undefined, "fr-FR,he-IL;q=0.9,en;q=0.8")).toBe("he");
    expect(chooseLocale("xx", "iw")).toBe("he");
  });

  it("falls back to English", () => {
    expect(chooseLocale(undefined, null)).toBe("en");
    expect(chooseLocale(undefined, "fr,de")).toBe("en");
  });
});
