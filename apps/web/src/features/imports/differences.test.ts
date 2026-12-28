import { expect, it } from "vitest";
import { differences } from "./differences";

const paid = { price: "10", currency: "EUR", source: "", notes: "" };

it("tells a value that is filled in from one that is replaced", () => {
  expect(differences(paid, { ...paid, price: "12", source: "Card fair" })).toEqual([
    { name: "price", isReplaced: true },
    { name: "source", isReplaced: false },
  ]);
});

it("shows an amount again when only its currency changes", () => {
  expect(differences(paid, { ...paid, currency: "USD" })).toEqual([
    { name: "price", isReplaced: true },
  ]);
  expect(differences(paid, paid)).toEqual([]);
});
