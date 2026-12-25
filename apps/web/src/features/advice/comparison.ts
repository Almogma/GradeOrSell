/** More columns than this do not fit next to each other. */
export const MOST_COMPARED = 4;

export const compareAddress = (ids: string[]) =>
  `/opportunities/compare?${new URLSearchParams(ids.map((id) => ["card", id]))}`;

export const comparedIds = (params: Pick<URLSearchParams, "getAll">) =>
  [...new Set(params.getAll("card"))].slice(0, MOST_COMPARED);

/**
 * The columns with the best number, or none when there is nothing to choose between.
 * A number that is not known neither wins nor loses.
 */
export function best(values: (number | null)[], isHigherBetter: boolean): Set<number> {
  const known = values.filter((value) => value !== null);
  if (new Set(known).size < 2) return new Set();
  const top = isHigherBetter ? Math.max(...known) : Math.min(...known);
  return new Set(values.flatMap((value, column) => (value === top ? [column] : [])));
}
