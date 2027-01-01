import { describe, expect, it } from "vitest";
import { progress, toAmount } from "./amounts";

describe("toAmount", () => {
  it.each([
    ["12", "12"],
    ["4,5", "4.5"],
    [" 4.50 ", "4.50"],
    ["0", "0"],
    ["1,200", "1200"],
    ["1.200", "1200"],
    ["1,234,567.89", "1234567.89"],
    ["1.234,5", "1234.5"],
  ])("reads %s as %s", (text, amount) => expect(toAmount(text)).toBe(amount));

  it.each(["", "0,125", "abc", "-5", "1,2,3", "5$", "1e3", "1.23456"])("refuses %s", (text) =>
    expect(toAmount(text)).toBeNull(),
  );
});

describe("progress", () => {
  const totals = { copies: 10, without_cost: 8, value: "200", value_with_cost: "20" };

  it("adds what was filled in since", () => {
    const filled = [
      { ids: ["a", "b"], value: "40" },
      { ids: ["c"], value: null },
    ];
    expect(progress(totals, [])).toEqual({ known: 2, copies: 10, share: 0.1 });
    expect(progress(totals, filled)).toEqual({ known: 5, copies: 10, share: 0.5 });
  });

  it("does not know a share without values", () => {
    expect(progress({ ...totals, value: "0", value_with_cost: "0" }, []).share).toBeNull();
  });
});
