import type { CardFormat } from "./card-format";
import { sideLengths, type Quad } from "./geometry";
import type { Raster } from "./raster";

export type QualityLevel = "good" | "warn" | "bad";
export type QualityFinding = {
  check: "framing" | "detail" | "angle" | "focus" | "light" | "glare";
  level: QualityLevel;
  /** What to do about it, as a message key. Null when nothing is wrong. */
  advice:
    | "showWholeCard"
    | "moveCloser"
    | "holdParallel"
    | "refocus"
    | "moreLight"
    | "lessLight"
    | "avoidGlare"
    | null;
};

/** What is known from the outline alone, before the photo is taken. */
export type OutlineContext = {
  photo: { width: number; height: number };
  quad: Quad;
  format: CardFormat;
};

export type QualityContext = OutlineContext & {
  /** The flattened card and its brightness. */
  card: Raster;
  luma: Float32Array;
};

/** One reason a photo may be unfit. New checks are added to the list, not to the pipeline. */
export interface QualityCheck<Context extends OutlineContext = QualityContext> {
  run(context: Context): QualityFinding;
}

const ok = (check: QualityFinding["check"]): QualityFinding => ({
  check,
  level: "good",
  advice: null,
});

export class FramingCheck implements QualityCheck<OutlineContext> {
  run({ photo, quad }: OutlineContext): QualityFinding {
    const slack = Math.max(photo.width, photo.height) * 0.002;
    const cut = quad.some(
      (p) => p.x < slack || p.y < slack || p.x > photo.width - slack || p.y > photo.height - slack,
    );
    return cut ? { check: "framing", level: "bad", advice: "showWholeCard" } : ok("framing");
  }
}

/** Photo pixels per millimetre of card. Whitening and fine lines need many. */
export class DetailCheck implements QualityCheck<OutlineContext> {
  run({ quad, format }: OutlineContext): QualityFinding {
    const [top, right, bottom, left] = sideLengths(quad);
    const density = Math.min(
      Math.min(top, bottom) / format.widthMm,
      Math.min(left, right) / format.heightMm,
    );
    if (density >= 15) return ok("detail");
    return { check: "detail", level: density >= 9 ? "warn" : "bad", advice: "moveCloser" };
  }
}

export class AngleCheck implements QualityCheck<OutlineContext> {
  run({ quad }: OutlineContext): QualityFinding {
    const [top, right, bottom, left] = sideLengths(quad);
    const ratio = (a: number, b: number) => Math.max(a, b) / Math.min(a, b) - 1;
    const tilt = Math.max(ratio(top, bottom), ratio(left, right));
    if (tilt < 0.06) return ok("angle");
    return { check: "angle", level: tilt < 0.16 ? "warn" : "bad", advice: "holdParallel" };
  }
}

/**
 * How many millimetres of card a sharp printed line is smeared over. Artwork also has soft
 * gradients, so the sharper fifth of all edges is what counts.
 */
export class FocusCheck implements QualityCheck {
  constructor(
    private readonly warnAboveMm = 0.28,
    private readonly badAboveMm = 0.45,
  ) {}

  run({ card, luma, format }: QualityContext): QualityFinding {
    const widths = [
      this.smear(luma, card.width, card.height, 1),
      this.smear(luma, card.width, card.height, card.width),
    ];
    // The worse direction decides, because a moving hand smears only one.
    const smearMm = (Math.max(...widths) * format.widthMm) / card.width;
    if (smearMm <= this.warnAboveMm) return ok("focus");
    return {
      check: "focus",
      level: smearMm <= this.badAboveMm ? "warn" : "bad",
      advice: "refocus",
    };
  }

  /** Edge width in pixels along rows (stride 1) or columns (stride width). */
  smear(luma: Float32Array, width: number, height: number, stride: number): number {
    const radius = 12;
    const widths: number[] = [];
    for (let y = radius; y < height - radius; y += 3) {
      for (let x = radius; x < width - radius; x++) {
        const p = y * width + x;
        const step = Math.abs(luma[p + stride]! - luma[p - stride]!) / 2;
        // Weaker steps are sensor noise.
        if (step < 5) continue;
        const before = Math.abs(luma[p]! - luma[p - 2 * stride]!) / 2;
        const after = Math.abs(luma[p + 2 * stride]! - luma[p]!) / 2;
        if (step < before || step < after) continue;
        const rise = Math.abs(luma[p + radius * stride]! - luma[p - radius * stride]!);
        if (rise > 40) widths.push(rise / step);
      }
    }
    if (widths.length < 150) return Infinity;
    return widths.sort((a, b) => a - b)[Math.floor(widths.length * 0.2)]!;
  }
}

export class LightCheck implements QualityCheck {
  run({ luma }: QualityContext): QualityFinding {
    const histogram = new Uint32Array(256);
    for (const value of luma) histogram[Math.min(255, Math.max(0, Math.round(value)))]!++;
    let seen = 0;
    let bright = 0;
    while (bright < 255 && (seen += histogram[bright]!) < luma.length * 0.95) bright++;
    const clipped = (histogram[254]! + histogram[255]!) / luma.length;
    if (bright < 70) return { check: "light", level: "bad", advice: "moreLight" };
    if (bright < 110) return { check: "light", level: "warn", advice: "moreLight" };
    if (clipped > 0.25) return { check: "light", level: "bad", advice: "lessLight" };
    return clipped > 0.12 ? { check: "light", level: "warn", advice: "lessLight" } : ok("light");
  }
}

/** Reflections burn out to pure white in patches. Paper that is lit well does not. */
export class GlareCheck implements QualityCheck {
  run({ card }: QualityContext): QualityFinding {
    const cell = Math.max(4, Math.round(card.width / 42));
    let burnt = 0;
    let cells = 0;
    for (let top = 0; top + cell <= card.height; top += cell) {
      for (let left = 0; left + cell <= card.width; left += cell) {
        let white = 0;
        for (let y = top; y < top + cell; y += 2) {
          for (let x = left; x < left + cell; x += 2) {
            const i = (y * card.width + x) * 4;
            if (Math.min(card.data[i]!, card.data[i + 1]!, card.data[i + 2]!) >= 252) white++;
          }
        }
        cells++;
        if (white > Math.ceil(cell / 2) ** 2 * 0.9) burnt++;
      }
    }
    const share = burnt / cells;
    if (share < 0.004) return ok("glare");
    return { check: "glare", level: share < 0.03 ? "warn" : "bad", advice: "avoidGlare" };
  }
}

/** Cheap enough to run on every preview frame. */
export const outlineChecks = (): QualityCheck<OutlineContext>[] => [
  new FramingCheck(),
  new DetailCheck(),
  new AngleCheck(),
];

export const standardChecks = (): QualityCheck[] => [
  ...outlineChecks(),
  new FocusCheck(),
  new LightCheck(),
  new GlareCheck(),
];
