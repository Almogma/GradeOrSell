import type { AxisCentering, Centering } from "./centering";

export type CardSide = "front" | "back";

/**
 * Published centering limits, as the larger share in percent. Only limits read on the
 * company's own page belong here. Meeting one says nothing about the rest of the card.
 */
export const centeringStandards = [
  {
    key: "psa10",
    company: "PSA",
    label: "PSA 10",
    front: 55,
    back: 75,
    source: "https://www.psacard.com/resources/gradingstandards",
  },
  {
    key: "cgc10",
    company: "CGC",
    label: "CGC Gem Mint 10",
    front: 55,
    back: 75,
    source: "https://www.cgccards.com/card-grading/grading-scale/",
  },
] as const;

export type CenteringVerdict = "within" | "borderline" | "outside";

/** `borderline` whenever the measurement error leaves the answer open. */
export function compareWithLimit({ horizontal, vertical }: Centering, limit: number) {
  const judge = ({ share, margin }: AxisCentering): CenteringVerdict => {
    if (share + margin <= limit) return "within";
    return share - margin > limit ? "outside" : "borderline";
  };
  const verdicts = [judge(horizontal), judge(vertical)];
  if (verdicts.includes("outside")) return "outside" as const;
  return verdicts.includes("borderline") ? ("borderline" as const) : ("within" as const);
}
