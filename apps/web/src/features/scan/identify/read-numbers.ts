import type { Pixels } from "../protocol";
import { findCardNumbers } from "./card-numbers";
import { redraw, stretchContrast, type GrayImage } from "./gray-image";
import { findTextLines } from "./text-lines";

/** The foot of the card, where all supported games print the number. */
const STRIP_MM = 11;
/** Collector numbers are printed in italics that lean by about this much. */
const ITALIC_SLANT = 0.2;

/** Turns a picture of one line of print into text. */
export type Recognise = (line: GrayImage) => Promise<string>;

/** Collector numbers printed on a flattened card, most telling first. */
export async function readCardNumbers(
  card: Pixels,
  pxPerMm: number,
  recognise: Recognise,
): Promise<string[]> {
  const texts: string[] = [];
  for (const line of findTextLines(card, pxPerMm, STRIP_MM)) {
    const text = await recognise(line);
    texts.push(text);
    // Reading again in other ways catches most single mistakes, above all in "-" and "/".
    if ((text.match(/\d/g)?.length ?? 0) < 2) continue;
    texts.push(await recognise(redraw(line, 1.5)));
    texts.push(await recognise(redraw(stretchContrast(line), 1.5, ITALIC_SLANT)));
    // The first or last characters may have run into the artwork beside them.
    texts.push(await recognise(line.wider));
  }
  return findCardNumbers(texts.join("\n"));
}
