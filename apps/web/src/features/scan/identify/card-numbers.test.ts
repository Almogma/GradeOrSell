import { describe, expect, it } from "vitest";
import { findCardNumbers } from "./card-numbers";

describe("findCardNumbers", () => {
  it.each([
    ["OP05-119 SEC", ["OP05-119"]],
    ["ST01-001", ["ST01-001"]],
    ["P-001", ["P-001"]],
    ["136/189 *", ["136/189"]],
    // Mistakes seen in tests of the reader.
    ["NOP16-001", ["OP16-001"]],
    ["EBO1-006SR", ["EB01-006"]],
    ["0P05-1I9", ["OP05-119"]],
    ["0P05 - 119", ["OP05-119"]],
    ["2024OP05-119", ["OP05-119"]],
    ["OPO05-119SR", ["OP05-119"]],
    ["ST13003", ["ST13-003"]],
    ["O25/165", ["025/165"]],
    ["OP05-119 text OP05-119", ["OP05-119"]],
  ])("reads %s", (text, expected) => {
    expect(findCardNumbers(text)).toEqual(expected);
  });

  it("puts the number that was read most often first", () => {
    expect(findCardNumbers("P01-016 OP01-016 OP01-016")).toEqual(["OP01-016", "P01-016"]);
  });

  it.each(["", "Illustrator", "©2024 Maker", "TWO-WAY", "AND/ORX"])("finds none in %s", (text) => {
    expect(findCardNumbers(text)).toEqual([]);
  });
});
