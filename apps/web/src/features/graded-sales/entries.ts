import type { SalesEntry } from "@/lib/api/client";

const PARTS = ["title", "number", "set_name", "variety"] as const;
const NOTHING_SPECIAL = new Set(["", "base", "base / no variant"]);

/** What all entries say alike, and for each of them what only it says. */
export function compareEntries(entries: SalesEntry[]) {
  const differing = PARTS.filter((part) => new Set(entries.map((entry) => entry[part])).size > 1);
  const [first] = entries;
  return {
    shared: PARTS.filter((part) => !differing.includes(part))
      .map((part) => first?.[part] ?? "")
      .filter((word) => !NOTHING_SPECIAL.has(word.toLowerCase())),
    /** Empty for the regular version. */
    own: (entry: SalesEntry) =>
      differing
        .map((part) => entry[part])
        .filter((word) => !NOTHING_SPECIAL.has(word.toLowerCase())),
  };
}
