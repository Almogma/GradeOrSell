import type { Pixels } from "../protocol";
import { luma } from "../vision/raster";

/** One line of print, cut out as dark text on a light ground. */
export type TextLine = {
  x: number;
  y: number;
  width: number;
  height: number;
  /** Brightness from 0 to 255, row by row. */
  gray: Uint8ClampedArray<ArrayBuffer>;
  characters: number;
};

type Box = { left: number; top: number; right: number; bottom: number };

const CONTRAST = 24;
const MIN_HEIGHT_MM = 0.8;
const MAX_HEIGHT_MM = 3.2;
const MAX_LINES = 14;

/**
 * Finds lines of small print at the foot of a card. The text reader is made for pages and
 * sees nothing when artwork surrounds the print, so it is given single lines instead.
 */
export function findTextLines(card: Pixels, pxPerMm: number, stripMm: number): TextLine[] {
  const { width } = card;
  const height = Math.min(card.height, Math.round(stripMm * pxPerMm));
  const top = card.height - height;
  const gray = new Float32Array(width * height);
  for (let p = 0, i = top * width * 4; p < gray.length; p++, i += 4) {
    gray[p] = luma(card.data[i]!, card.data[i + 1]!, card.data[i + 2]!);
  }
  const around = localMean(gray, width, height, Math.round(1.4 * pxPerMm));
  const lines = [1, -1].flatMap((sign) => {
    const ink = gray.map((value, p) => ((value - around[p]!) * sign > CONTRAST ? 1 : 0));
    const characters = shapes(ink, width, height).filter((box) => isCharacter(box, pxPerMm));
    return group(characters).map((boxes) => cut(gray, width, height, boxes, sign > 0));
  });
  return lines
    .sort((a, b) => Math.min(b.characters, 9) - Math.min(a.characters, 9) || b.height - a.height)
    .slice(0, MAX_LINES)
    .map((line) => ({ ...line, y: line.y + top }));
}

/** Mean of the square around each pixel, from a table of running sums. */
function localMean(gray: Float32Array, width: number, height: number, radius: number) {
  const sums = new Float64Array((width + 1) * (height + 1));
  for (let y = 0; y < height; y++) {
    let row = 0;
    for (let x = 0; x < width; x++) {
      row += gray[y * width + x]!;
      sums[(y + 1) * (width + 1) + x + 1] = sums[y * (width + 1) + x + 1]! + row;
    }
  }
  return gray.map((_, p) => {
    const x = p % width;
    const y = (p - x) / width;
    const x0 = Math.max(0, x - radius);
    const x1 = Math.min(width, x + radius + 1);
    const y0 = Math.max(0, y - radius) * (width + 1);
    const y1 = Math.min(height, y + radius + 1) * (width + 1);
    const area = (x1 - x0) * ((y1 - y0) / (width + 1));
    return (sums[y1 + x1]! - sums[y0 + x1]! - sums[y1 + x0]! + sums[y0 + x0]!) / area;
  });
}

function shapes(ink: Float32Array, width: number, height: number): Box[] {
  const seen = new Uint8Array(ink.length);
  const boxes: Box[] = [];
  const stack: number[] = [];
  for (let start = 0; start < ink.length; start++) {
    if (!ink[start] || seen[start]) continue;
    seen[start] = 1;
    stack.push(start);
    const box = { left: width, top: height, right: 0, bottom: 0 };
    while (stack.length) {
      const p = stack.pop()!;
      const x = p % width;
      const y = (p - x) / width;
      box.left = Math.min(box.left, x);
      box.right = Math.max(box.right, x + 1);
      box.top = Math.min(box.top, y);
      box.bottom = Math.max(box.bottom, y + 1);
      for (let ny = Math.max(0, y - 1); ny <= Math.min(height - 1, y + 1); ny++) {
        for (let nx = Math.max(0, x - 1); nx <= Math.min(width - 1, x + 1); nx++) {
          const q = ny * width + nx;
          if (ink[q] && !seen[q]) {
            seen[q] = 1;
            stack.push(q);
          }
        }
      }
    }
    boxes.push(box);
  }
  return boxes;
}

const widthOf = (boxes: Box[]) => boxes[boxes.length - 1]!.right - boxes[0]!.left;
const heightOf = (box: Box) => box.bottom - box.top;

function isCharacter(box: Box, pxPerMm: number): boolean {
  const height = heightOf(box);
  const width = box.right - box.left;
  return (
    height >= MIN_HEIGHT_MM * pxPerMm &&
    height <= MAX_HEIGHT_MM * pxPerMm &&
    // In a soft photo several characters touch. A "1" is narrow.
    width <= height * 6 &&
    width >= height * 0.1
  );
}

/** Joins neighbours of similar height on one line. A hyphen is too small to be a shape. */
function group(characters: Box[]): Box[][] {
  const lines: Box[][] = [];
  for (const box of [...characters].sort((a, b) => a.left - b.left)) {
    const line = lines.find((boxes) => {
      const last = boxes[boxes.length - 1]!;
      const taller = Math.max(heightOf(last), heightOf(box));
      return (
        Math.min(heightOf(last), heightOf(box)) > taller * 0.7 &&
        Math.abs(last.top + last.bottom - box.top - box.bottom) / 2 < taller * 0.3 &&
        box.left - last.right < taller * 1.6 &&
        box.left - last.right > -taller * 0.3
      );
    });
    if (line) line.push(box);
    else lines.push([box]);
  }
  return lines.filter((boxes) => boxes.length >= 3 || widthOf(boxes) > 2.5 * heightOf(boxes[0]!));
}

function cut(
  gray: Float32Array,
  width: number,
  height: number,
  boxes: Box[],
  lightText: boolean,
): TextLine {
  const tallest = Math.max(...boxes.map(heightOf));
  const pad = Math.round(tallest * 0.35);
  const x0 = Math.max(0, Math.min(...boxes.map((b) => b.left)) - pad);
  const x1 = Math.min(width, Math.max(...boxes.map((b) => b.right)) + pad);
  const y0 = Math.max(0, Math.min(...boxes.map((b) => b.top)) - pad);
  const y1 = Math.min(height, Math.max(...boxes.map((b) => b.bottom)) + pad);
  const line = {
    x: x0,
    y: y0,
    width: x1 - x0,
    height: y1 - y0,
    gray: new Uint8ClampedArray((x1 - x0) * (y1 - y0)),
    characters: boxes.length,
  };
  for (let y = y0; y < y1; y++) {
    for (let x = x0; x < x1; x++) {
      const value = gray[y * width + x]!;
      line.gray[(y - y0) * line.width + x - x0] = lightText ? 255 - value : value;
    }
  }
  return line;
}
