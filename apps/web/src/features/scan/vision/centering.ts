import type { CardFormat } from "./card-format";
import { fitLine, median } from "./geometry";
import { colourDistance, type Raster, type Rgb } from "./raster";

export const sides = ["top", "right", "bottom", "left"] as const;
export type Side = (typeof sides)[number];

/** Width of the printed border at each side, in millimetres. */
export type Borders = Record<Side, number>;

export type BorderReading =
  | { found: true; widthMm: number; errorMm: number; support: number }
  /** `noBorder`: artwork runs to the edge. `unclear`: a border with no straight inner line. */
  | { found: false; reason: "noBorder" | "unclear" };

export type AxisCentering = {
  /** The larger border as a percentage of both: 50 is perfect, 60 means 60/40. */
  share: number;
  /** The true share is expected within this many points of `share`. */
  margin: number;
  /** The side with the larger border. */
  wider: Side;
};

export type Centering = { horizontal: AxisCentering; vertical: AxisCentering };

export function centeringFrom(borders: Borders, errorMm: Borders): Centering {
  const axis = (first: Side, second: Side): AxisCentering => {
    const a = borders[first];
    const b = borders[second];
    const total = a + b;
    if (total <= 0) return { share: 50, margin: 50, wider: first };
    const margin = (100 * Math.hypot(b * errorMm[first], a * errorMm[second])) / (total * total);
    return {
      share: (100 * Math.max(a, b)) / total,
      margin: Math.min(50, margin),
      wider: a >= b ? first : second,
    };
  };
  return { horizontal: axis("left", "right"), vertical: axis("top", "bottom") };
}

const SCANS = 90;
/** The band whose colour stands for the border: inside the worn edge, outside the frame. */
const REFERENCE_MM = [0.5, 1.1] as const;
const MAX_BORDER_MM = 14;

/** Measures the printed border of a flattened card. */
export class BorderMeter {
  constructor(private readonly colourTolerance = 26) {}

  measure(card: Raster, format: CardFormat): Record<Side, BorderReading> {
    return {
      top: this.measureSide(card, format, "top"),
      right: this.measureSide(card, format, "right"),
      bottom: this.measureSide(card, format, "bottom"),
      left: this.measureSide(card, format, "left"),
    };
  }

  private measureSide(card: Raster, format: CardFormat, side: Side): BorderReading {
    const pxPerMm = card.width / format.widthMm;
    const upright = side === "top" || side === "bottom";
    const length = upright ? card.width : card.height;
    /** Colour at a distance along the side and a depth into the card. */
    const colourAt = (along: number, depth: number): Rgb => {
      if (side === "top") return card.sample(along, depth);
      if (side === "bottom") return card.sample(along, card.height - depth);
      if (side === "left") return card.sample(depth, along);
      return card.sample(card.width - depth, along);
    };

    const scans = Array.from(
      { length: SCANS },
      (_, i) => (0.14 + (0.72 * i) / (SCANS - 1)) * length,
    );
    const bands = scans.map((along) => {
      const colours: Rgb[] = [];
      for (let d = REFERENCE_MM[0] * pxPerMm; d <= REFERENCE_MM[1] * pxPerMm; d += 2) {
        colours.push(colourAt(along, d));
      }
      return medianColour(colours);
    });
    const border = medianColour(bands);
    const uniform = bands.filter((c) => colourDistance(c, border) < this.colourTolerance * 1.5);
    if (uniform.length < SCANS * 0.6) return { found: false, reason: "noBorder" };

    const holdPx = Math.max(3, Math.round(0.3 * pxPerMm));
    const samples: { t: number; offset: number }[] = [];
    scans.forEach((along, i) => {
      // Compare with this scan's own border colour, which follows uneven light.
      const reference = bands[i]!;
      if (colourDistance(reference, border) >= this.colourTolerance * 1.5) return;
      let run = 0;
      for (let d = REFERENCE_MM[1] * pxPerMm; d <= MAX_BORDER_MM * pxPerMm; d++) {
        run = colourDistance(colourAt(along, d), reference) > this.colourTolerance ? run + 1 : 0;
        if (run === holdPx) {
          samples.push({ t: along / length - 0.5, offset: (d - holdPx + 1) / pxPerMm });
          return;
        }
      }
    });
    const fit = fitLine(samples, SCANS, 0.18, 2);
    if (!fit || fit.support < 0.45) return { found: false, reason: "unclear" };
    // The colour had changed where the search began, so where it changed is not known.
    if (fit.offset < REFERENCE_MM[1] + 0.1) return { found: false, reason: "unclear" };
    return {
      found: true,
      widthMm: fit.offset,
      // Print edges and the card outline are each good to about a twentieth of a millimetre.
      errorMm: Math.hypot(0.07, fit.spread),
      support: fit.support,
    };
  }
}

function medianColour(colours: readonly Rgb[]): Rgb {
  const channel = (k: 0 | 1 | 2) => median(colours.map((c) => c[k]));
  return [channel(0), channel(1), channel(2)];
}
