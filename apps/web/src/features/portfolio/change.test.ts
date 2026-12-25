import { describe, expect, it } from "vitest";
import { changeOf } from "./change";

const point = (amount: string) => ({ at: "2026-01-01T00:00:00Z", amount });

describe("change of value", () => {
  it("compares the ends", () => {
    expect(changeOf([point("200"), point("900"), point("150")])).toEqual({
      amount: -50,
      fraction: -0.25,
    });
  });
  it("says nothing without a start", () => {
    expect(changeOf([])).toBeUndefined();
    expect(changeOf([point("0"), point("5")])).toBeUndefined();
  });
});
