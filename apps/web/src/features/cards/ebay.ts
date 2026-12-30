import type { CardInfo } from "@/lib/api/client";

/** What to look for: a graded card, or null for one that no company graded. */
export type SoldGrade = { company: string; grade: string } | null;

type Searched = Pick<CardInfo, "kind" | "name" | "number" | "set_name" | "language"> & {
  /** What sellers write for this version. One of them is enough. */
  version_words?: string[];
};

/**
 * eBay's own page with sold items, newest first. The user reads it there. Nothing is collected
 * from it: eBay gives its sales data only to partners it selects.
 */
export function soldSearchUrl(card: Searched, grade: SoldGrade): string {
  return searchUrl(card, grade, { LH_Sold: "1", LH_Complete: "1", _sop: "13" });
}

/** eBay's own page with copies on sale up to a price in dollars, the cheapest first. */
export function offerSearchUrl(card: Searched, most: number, grade: SoldGrade = null): string {
  return searchUrl(card, grade, { _udhi: String(Math.floor(most)), _sop: "15" });
}

function searchUrl(card: Searched, grade: SoldGrade, limits: Record<string, string>): string {
  // Sellers write "Monkey D Luffy", and rarely what stands in brackets.
  const name = card.name.replace(/\([^)]*\)|\[[^\]]*\]/g, " ").replaceAll(".", " ");
  const words =
    card.kind === "sealed"
      ? [name, card.set_name]
      : [
          name,
          card.number,
          card.version_words?.length ? `(${card.version_words.join(",")})` : "",
          card.language === "ja" ? "Japanese" : "",
          grade ? `"${grade.company} ${grade.grade}"` : "-PSA -BGS -CGC -SGC",
        ];
  const query = new URLSearchParams({
    _nkw: words.join(" ").replace(/\s+/g, " ").trim(),
    ...limits,
  });
  return `https://www.ebay.com/sch/i.html?${query}`;
}
