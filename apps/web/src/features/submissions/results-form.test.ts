import { describe, expect, it } from "vitest";
import type { SubmissionItem } from "@/lib/api/client";
import { changedResults, NOT_GRADED, toRow } from "./results-form";

const item: SubmissionItem = {
  id: "1",
  card: null,
  name: "Test",
  number: "T-1",
  outcome: "pending",
  grade: null,
  grade_label: "",
  certification_number: "",
  cost: null,
  expected_gain: null,
  actual_gain: null,
};

describe("results of a submission", () => {
  it("send only what changed", () => {
    const graded = { ...item, id: "2", outcome: "graded", grade: "9" } as const;
    const rows = {
      "1": { choice: "10", certification: " 123 " },
      "2": toRow(graded),
    };
    expect(changedResults([item, graded], rows)).toEqual([
      {
        item_id: "1",
        outcome: "graded",
        grade: "10",
        grade_label: "",
        certification_number: "123",
      },
    ]);
  });

  it("drop the number of a card that was not graded", () => {
    const rows = { "1": { choice: NOT_GRADED, certification: "123" } };
    expect(changedResults([item], rows)[0]).toMatchObject({
      outcome: "not_graded",
      grade: null,
      certification_number: "",
    });
  });

  it("keep a label without a number", () => {
    const authentic = { ...item, outcome: "graded", grade_label: "Authentic" } as const;
    const rows = { "1": { choice: toRow(authentic).choice, certification: "7" } };
    expect(changedResults([authentic], rows)[0]).toMatchObject({
      grade: null,
      grade_label: "Authentic",
      certification_number: "7",
    });
  });
});
