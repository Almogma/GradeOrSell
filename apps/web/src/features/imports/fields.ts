import type { ImportReview } from "@/lib/api/client";
import type messages from "@/messages/en.json";

export type FieldName = keyof (typeof messages)["importFields"];
export type Issue = ImportReview["problems"][number]["issues"][number];

/** The field to correct for each problem. */
export const fieldOf = {
  no_name: "name",
  no_set: "set_name",
  unknown_game: "game",
  unknown_language: "language",
  unknown_condition: "condition",
  unknown_grade: "grade",
  bad_quantity: "quantity",
  bad_amount: "price",
  bad_date: "acquired_on",
  unknown_currency: "currency",
  too_long: "name",
  name_conflict: "name",
  certification_taken: "certification_number",
  mixed_currency: "currency",
} as const satisfies Record<Issue, FieldName>;

/** Use a column for one field. Neither a column nor a field is used twice. */
export function assignColumn(
  mapping: Readonly<Record<string, number>>,
  column: number,
  field: FieldName | "",
): Record<string, number> {
  const others = Object.entries(mapping).filter(
    ([name, index]) => index !== column && name !== field,
  );
  return Object.fromEntries(field ? [...others, [field, column]] : others);
}
