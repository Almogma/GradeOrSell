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
    ["1357131", ["135/131"]],
    ["25372174", ["253/217"]],
    ["12517236", ["251/236"]],
    ["2067/165", ["206/165", "067/165"]],
    ["1354131", ["135/131"]],
    ["11997165805", ["199/165"]],
    ["1667/14 166/142", ["166/142", "667/14"]],
    ["30/191 30/191 230/191", ["230/191"]],
    ["P10-119 OP10-119", ["OP10-119"]],
    ["136/189 1357131", ["136/189"]],
    ["OP05-119 text OP05-119", ["OP05-119"]],
  ])("reads %s", (text, expected) => {
    expect(findCardNumbers(text)).toEqual(expected);
  });

  it("puts the number that was read most often first", () => {
    expect(findCardNumbers("OP01-010 OP01-016 OP01-016")).toEqual(["OP01-016", "OP01-010"]);
  });

  it.each([
    "",
    "Illustrator",
    "©2024 Maker",
    "TWO-WAY",
    "AND/ORX",
    "1995-2000",
    "122771",
    "1357931",
  ])("finds none in %s", (text) => {
    expect(findCardNumbers(text)).toEqual([]);
  });
});
