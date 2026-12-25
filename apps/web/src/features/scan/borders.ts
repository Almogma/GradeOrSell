import type { Reading } from "./use-scan";
import { sides, type Borders, type Side } from "./vision/centering";

/** A line placed by hand is trusted to about this much. */
const HAND_ERROR_MM = 0.15;
/** Where an unknown line waits for a person to move it. */
const STARTING_WIDTH_MM = 3;

export type KnownBorders = {
  known: Record<Side, boolean>;
  complete: boolean;
  widths: Borders;
  errors: Borders;
};

/** What was measured, with a person's corrections on top. */
export function combineBorders(reading: Reading, moved: Partial<Borders>): KnownBorders {
  const pick = <T>(value: (side: Side) => T): Record<Side, T> => ({
    top: value("top"),
    right: value("right"),
    bottom: value("bottom"),
    left: value("left"),
  });
  const known = pick((side) => moved[side] !== undefined || reading.borders[side].found);
  return {
    known,
    complete: sides.every((side) => known[side]),
    widths: pick((side) => {
      const found = reading.borders[side];
      return moved[side] ?? (found.found ? found.widthMm : STARTING_WIDTH_MM);
    }),
    errors: pick((side) => {
      const found = reading.borders[side];
      return moved[side] === undefined && found.found ? found.errorMm : HAND_ERROR_MM;
    }),
  };
}
