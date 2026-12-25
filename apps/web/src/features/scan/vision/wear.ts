import type { CardFormat } from "./card-format";
import { median } from "./geometry";
import { luma, type Raster } from "./raster";
import { sides, type Side } from "./centering";

/** A light spot at the edge of a darker border. Whitening looks like this; so does dust. */
export type Mark = { side: Side; x: number; y: number; width: number; height: number };

export type WearReading =
  | { checked: true; marks: Mark[] }
  /** `lightBorder`: whitening cannot be told from the border. `edgeUncertain`: the outline
   *  is off by more than whitening is wide, or the surface behind the card is showing. */
  | { checked: false; reason: "lightBorder" | "edgeUncertain" };

/** Below this brightness a border is dark enough for exposed white paper to stand out. */
const DARK_BORDER = 165;
const DEPTH_MM = [0.15, 0.6] as const;
const STEP_MM = 0.1;
const MIN_LENGTH_MM = 0.3;

/**
 * Points at places worth a closer look. It is not a condition score: dents, creases and
 * scratches do not show here, and nothing found does not mean nothing is there.
 */
export class EdgeWearFinder {
  find(card: Raster, format: CardFormat): Record<Side, WearReading> {
    const read = (side: Side) => this.findSide(card, format, side);
    return { top: read("top"), right: read("right"), bottom: read("bottom"), left: read("left") };
  }

  private findSide(card: Raster, format: CardFormat, side: Side): WearReading {
    const px = card.width / format.widthMm;
    const upright = side === "top" || side === "bottom";
    const lengthMm = upright ? format.widthMm : format.heightMm;
    const at = (alongMm: number, depthMm: number): number => {
      const along = alongMm * px;
      const depth = depthMm * px;
      const [r, g, b] =
        side === "top"
          ? card.sample(along, depth)
          : side === "bottom"
            ? card.sample(along, card.height - depth)
            : side === "left"
              ? card.sample(depth, along)
              : card.sample(card.width - depth, along);
      return luma(r, g, b);
    };

    // The rounded ends are left to the corner close-ups.
    const start = format.cornerRadiusMm + 0.5;
    const count = Math.floor((lengthMm - 2 * start) / STEP_MM);
    const border: number[] = [];
    const lightest: number[] = [];
    for (let i = 0; i < count; i++) {
      const along = start + i * STEP_MM;
      border.push((at(along, 0.9) + at(along, 1.05) + at(along, 1.2)) / 3);
      let peak = 0;
      // Two neighbouring depths must agree, so a noisy pixel is not a mark.
      for (let d = DEPTH_MM[0]; d < DEPTH_MM[1]; d += 0.1) {
        peak = Math.max(peak, Math.min(at(along, d), at(along, d + 0.05)));
      }
      lightest.push(peak);
    }
    const typical = median(border);
    if (typical > DARK_BORDER) return { checked: false, reason: "lightBorder" };
    const threshold = Math.max(35, (255 - typical) * 0.28);
    const light = lightest.map((value, i) => {
      const nearby = Math.min(typical, median(border.slice(Math.max(0, i - 10), i + 11)));
      return value - nearby > threshold;
    });
    if (light.filter(Boolean).length > count * 0.4) {
      return { checked: false, reason: "edgeUncertain" };
    }

    const marks: Mark[] = [];
    for (let i = 0; i < count; i++) {
      if (!light[i]) continue;
      let end = i;
      // Join spots separated by less than half a millimetre.
      for (let k = i; k < Math.min(count, end + 6); k++) if (light[k]) end = k;
      const from = start + i * STEP_MM;
      const size = (end - i + 1) * STEP_MM;
      if (size >= MIN_LENGTH_MM) marks.push(this.mark(card, side, from * px, size * px, px));
      i = end;
    }
    return { checked: true, marks };
  }

  private mark(card: Raster, side: Side, along: number, length: number, px: number): Mark {
    const deep = 0.8 * px;
    if (side === "top") return { side, x: along, y: 0, width: length, height: deep };
    if (side === "bottom")
      return { side, x: along, y: card.height - deep, width: length, height: deep };
    if (side === "left") return { side, x: 0, y: along, width: deep, height: length };
    return { side, x: card.width - deep, y: along, width: deep, height: length };
  }
}

export const countMarks = (wear: Record<Side, WearReading>) =>
  sides.reduce((sum, side) => {
    const reading = wear[side];
    return sum + (reading.checked ? reading.marks.length : 0);
  }, 0);
