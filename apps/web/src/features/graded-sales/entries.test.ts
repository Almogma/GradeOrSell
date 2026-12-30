import { describe, expect, it } from "vitest";
import type { SalesEntry } from "@/lib/api/client";
import { compareEntries } from "./entries";

const entry = (variety: string, set_name = "Test Set"): SalesEntry => ({
  external_id: variety + set_name,
  title: "Pirate",
  number: "001",
  set_name,
  variety,
  sales: 1,
  url: "",
  graded: 0,
  ten_value: null,
  print: null,
});

describe("compareEntries", () => {
  it("says only what differs", () => {
    const [regular, errata] = [entry("Base / no variant"), entry("Errata")];
    const { shared, own } = compareEntries([regular, errata]);
    expect(shared).toEqual(["Pirate", "001", "Test Set"]);
    expect(own(regular)).toEqual([]);
    expect(own(errata)).toEqual(["Errata"]);
  });

  it("names the set when it is what differs", () => {
    const [one, two] = [entry("", "One"), entry("", "Two")];
    expect(compareEntries([one, two]).own(two)).toEqual(["Two"]);
  });

  it("leaves everything shared for a single entry", () => {
    const only = entry("Alternate Art");
    expect(compareEntries([only]).shared).toContain("Alternate Art");
    expect(compareEntries([]).shared).toEqual([]);
  });
});
