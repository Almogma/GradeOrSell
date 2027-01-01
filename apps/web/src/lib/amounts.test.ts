import { describe, expect, it } from "vitest";
import { AMOUNT, plainAmount } from "./amounts";

describe("plainAmount", () => {
  it.each([
    ["12", "12"],
    [" 12,5 ", "12.5"],
    ["1,200", "1200"],
    ["1,200.50", "1200.50"],
    ["1,234,567", "1234567"],
    ["0,125", "0.125"],
    ["0,1000", "0.1000"],
    ["1.235", "1.235"],
    ["", ""],
  ])("reads %j as %j", (text, amount) => expect(plainAmount(text)).toBe(amount));
});

describe("the pattern of the fields", () => {
  // As the browser applies it.
  const field = new RegExp(`^(?:${AMOUNT})$`, "v");

  it.each(["12", "12,5", "1,200", "1,200.50", "1,234,567", "1.2345"])("accepts %s", (text) =>
    expect(field.test(text)).toBe(true),
  );
  it.each(["-5", "1,2,3", "5$", "1e3", "1.23456"])("refuses %s", (text) =>
    expect(field.test(text)).toBe(false),
  );
});
