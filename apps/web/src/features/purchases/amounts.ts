/** How a page shows what was typed, before the server confirms it. */
export type Saved = { amount: string; currency: string };

/**
 * What somebody typed as an amount, for the API. Null when it is none.
 *
 * "4,5" is four and a half, and "1,200" is a thousand and two hundred: nobody types three
 * digits of cents, and reading it as 1.2 would be wrong by a thousand.
 */
export function toAmount(text: string): string | null {
  const plain = text.replace(/\s/g, "");
  if (/^[1-9]\d{0,2}(,\d{3})+(\.\d{1,2})?$/.test(plain)) return plain.replaceAll(",", "");
  if (/^[1-9]\d{0,2}(\.\d{3})+(,\d{1,2})?$/.test(plain)) {
    return plain.replaceAll(".", "").replace(",", ".");
  }
  return /^\d{1,11}([.,]\d{1,2})?$/.test(plain) ? plain.replace(",", ".") : null;
}

type Line = { ids: readonly string[]; value: string | null };
type Totals = { copies: number; without_cost: number; value: string; value_with_cost: string };

/** How much is known, together with what was filled in since the list was loaded. */
export function progress(totals: Totals, filled: readonly Line[]) {
  const copies = filled.reduce((sum, line) => sum + line.ids.length, 0);
  const value = filled.reduce((sum, line) => sum + Number(line.value ?? 0) * line.ids.length, 0);
  const whole = Number(totals.value);
  return {
    known: totals.copies - totals.without_cost + copies,
    copies: totals.copies,
    /** Of the value, from 0 to 1. Null when nothing has a value. */
    share: whole > 0 ? Math.min(1, (Number(totals.value_with_cost) + value) / whole) : null,
  };
}
