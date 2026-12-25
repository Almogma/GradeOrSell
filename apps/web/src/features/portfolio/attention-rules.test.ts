import { describe, expect, it } from "vitest";
import { isLate } from "./attention-rules";

describe("a submission is late", () => {
  it("only after the expected day has ended", () => {
    const expected_on = "2026-03-10";
    expect(isLate({ expected_on }, new Date(2026, 2, 10, 23, 59))).toBe(false);
    expect(isLate({ expected_on }, new Date(2026, 2, 11, 0, 0))).toBe(true);
  });

  it("never without an expected day", () => {
    expect(isLate({ expected_on: null }, new Date())).toBe(false);
  });
});
