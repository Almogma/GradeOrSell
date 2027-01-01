import { plainAmount } from "@/lib/amounts";
import type { CardInfo, CopyInfo } from "@/lib/api/client";

export type CardFormValues = { card: CardInfo; copy_info: CopyInfo; quantity: number };

/** Turn the submitted fields into what the API expects. Absent fields do not apply. */
export function readCardForm(form: FormData): CardFormValues {
  const text = (name: string) => String(form.get(name) ?? "").trim();
  // An empty amount is unknown, which is not the same as zero.
  const amount = (name: string) => plainAmount(text(name)) || null;
  const price = amount("price");
  const expenses = amount("expenses");
  const company = text("grading_company");
  return {
    // Every list value comes from the options, and the API checks it again.
    card: {
      game: text("game"),
      kind: text("kind") as CardInfo["kind"],
      set_code: text("set_code"),
      set_name: text("set_name"),
      number: text("number"),
      name: text("name"),
      language: text("language") as CardInfo["language"],
      rarity: text("rarity"),
      edition: text("edition"),
      finish: text("finish"),
      artwork: text("artwork"),
      detail: text("detail"),
      is_promo: form.has("is_promo"),
      is_reprint: form.has("is_reprint"),
    },
    copy_info: {
      collection_id: text("collection_id"),
      condition: (text("condition") || null) as CopyInfo["condition"],
      grading_company: (company || null) as CopyInfo["grading_company"],
      grade: company ? text("grade") || null : null,
      grade_label: company ? text("grade_label") : "",
      certification_number: company ? text("certification_number") : "",
      notes: text("notes"),
      acquired_on: text("acquired_on") || null,
      price,
      expenses,
      currency: (price || expenses ? text("currency") : null) as CopyInfo["currency"],
      source: text("source"),
    },
    quantity: Number(text("quantity") || 1),
  };
}
