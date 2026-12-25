import type { BorderReading } from "./centering";
import { CardInspector } from "./inspector";
import type { Quad } from "./geometry";
import type { Raster } from "./raster";
import { paintPhoto, type SyntheticCard } from "./synthetic";

/** Shared by the tests in this folder. The card is about 16 pixels per millimetre. */
export const size = [1300, 1640] as const;
export const upright: Quad = [
  { x: 120, y: 110 },
  { x: 1128, y: 110 },
  { x: 1128, y: 1518 },
  { x: 120, y: 1518 },
];
export const tilted: Quad = [
  { x: 168.4, y: 131.7 },
  { x: 1131.2, y: 98.3 },
  { x: 1170.6, y: 1489.1 },
  { x: 131.9, y: 1502.8 },
];
export const inspector = new CardInspector();

export function scan(quad: Quad, card: SyntheticCard, change = (photo: Raster) => photo) {
  const result = inspector.inspect(change(paintPhoto(...size, quad, card)), "standard");
  if (!result) throw new Error("No card found");
  return result;
}
export const level = (result: ReturnType<typeof scan>, check: string) =>
  result.quality.find((finding) => finding.check === check)?.level;
export const width = (reading: BorderReading) => (reading.found ? reading.widthMm : NaN);
