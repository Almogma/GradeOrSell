import { describe, expect, it } from "vitest";
import { readCardForm } from "./form-values";

function form(values: Record<string, string>): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
}

describe("readCardForm", () => {
  it("keeps an unknown price unknown", () => {
    const { copy_info: copy } = readCardForm(form({ price: "", currency: "USD" }));
    expect([copy.price, copy.expenses, copy.currency]).toEqual([null, null, null]);
  });

  it("keeps a price of zero, because the card was a gift", () => {
    const { copy_info: copy } = readCardForm(form({ price: "0", currency: "ILS" }));
    expect([copy.price, copy.currency]).toEqual(["0", "ILS"]);
  });

  it("accepts a decimal comma and never goes through a float", () => {
    expect(readCardForm(form({ price: "0,1000", currency: "EUR" })).copy_info.price).toBe("0.1000");
  });

  it("drops the grade of a card that is not graded", () => {
    const { copy_info: copy } = readCardForm(form({ grading_company: "", grade: "9" }));
    expect([copy.grading_company, copy.grade]).toEqual([null, null]);
  });
});
