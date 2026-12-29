import { describe, expect, it } from "vitest";
import { decide } from "./decision";

describe("decide", () => {
  it("follows the rules where they have an answer", () => {
    expect(decide("strong_grade", "unknown")).toBe("strong");
    expect(decide("sell_raw", "safe")).toBe("sell");
    expect(decide("monitor", "likely")).toBe("hold");
  });

  it("does not call a card that nobody looked at a strong one", () => {
    expect(decide("inspect", "safe")).toBe("consider");
    expect(decide("insufficient_data", "safe")).toBe("consider");
  });

  it("keeps apart what loses money and what is not known", () => {
    expect(decide("insufficient_data", "does_not_pay")).toBe("sell");
    expect(decide("insufficient_data", "unsure")).toBe("insufficient");
    expect(decide("insufficient_data", "unknown")).toBe("insufficient");
  });
});
