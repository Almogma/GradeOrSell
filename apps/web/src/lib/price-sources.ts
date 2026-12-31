/**
 * The sources of prices that ask for a link where theirs show, by the key that the API gives.
 * A source without an entry here is shown by its key and without a link.
 */
export const priceSources: Record<string, { name: string; url: string }> = {
  assetra: { name: "Assetra", url: "https://assetra.co" },
  pokeinvest: { name: "PokeInvest", url: "https://www.pokeinvest.io" },
  oneprice: { name: "OnePrice", url: "https://oneprice.io" },
};

/** The address of a source that the API names in words. */
export function addressOf(name: string): string | undefined {
  return Object.values(priceSources).find((source) => source.name === name)?.url;
}
