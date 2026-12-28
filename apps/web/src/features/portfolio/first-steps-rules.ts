export type Step = { name: "cards" | "costs" | "price"; done: boolean };

/** What an account has, and so which steps are behind it. Nothing is ticked by hand. */
export function stepsOf(account: {
  copies: number;
  raw: number;
  hasCosts: boolean;
  /** Ungraded printings by kind of advice. */
  advice: Partial<Record<string, number>>;
  /** Prices that were looked up without finding one to record. */
  answered: number;
}): Step[] {
  const cards: Step = { name: "cards", done: account.copies > 0 };
  // Graded cards and boxes have nothing to grade.
  if (cards.done && account.raw === 0) return [cards];
  const hasAdvice = Object.entries(account.advice).some(
    ([category, count]) => category !== "insufficient_data" && (count ?? 0) > 0,
  );
  return [
    cards,
    { name: "costs", done: account.hasCosts },
    { name: "price", done: hasAdvice || account.answered > 0 },
  ];
}
