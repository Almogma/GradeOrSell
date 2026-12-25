import type { CardInfo } from "@/lib/api/client";

/** What to look for: a graded card, or null for one that no company graded. */
export type SoldGrade = { company: string; grade: string } | null;

/**
 * eBay's own page with sold items, newest first. The user reads it there. Nothing is collected
 * from it: eBay gives its sales data only to partners it selects.
 */
export function soldSearchUrl(
  card: Pick<CardInfo, "kind" | "name" | "number" | "set_name" | "language">,
  grade: SoldGrade,
): string {
  // Sellers write "Monkey D Luffy", and rarely what stands in brackets.
  const name = card.name.replace(/\([^)]*\)|\[[^\]]*\]/g, " ").replaceAll(".", " ");
  const words =
    card.kind === "sealed"
      ? [name, card.set_name]
      : [
          name,
          card.number,
          card.language === "ja" ? "Japanese" : "",
          grade ? `"${grade.company} ${grade.grade}"` : "-PSA -BGS -CGC -SGC",
        ];
  const query = new URLSearchParams({
    _nkw: words.join(" ").replace(/\s+/g, " ").trim(),
    LH_Sold: "1",
    LH_Complete: "1",
    _sop: "13",
  });
  return `https://www.ebay.com/sch/i.html?${query}`;
}
