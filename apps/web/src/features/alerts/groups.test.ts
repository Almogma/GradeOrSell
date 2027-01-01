import { describe, expect, it } from "vitest";
import { fromAddress, toUpdates } from "./groups";

const parse = (address: string) =>
  fromAddress(Object.fromEntries(new URL(address, "http://x").searchParams));

describe("the address of the alerts", () => {
  it("leads from the summary to one kind of update", () => {
    expect(parse(toUpdates("price"))).toEqual({ group: "update", kind: "price" });
  });

  it("shows what needs an action without a known group or kind", () => {
    expect(parse("/alerts")).toEqual({ group: "action", kind: "" });
    expect(parse("/alerts?group=other&kind=price")).toEqual({ group: "action", kind: "" });
    expect(fromAddress({ group: ["update"], kind: ["buy"] })).toEqual({
      group: "action",
      kind: "",
    });
  });
});
