import type { Pixels } from "../protocol";
import { luma } from "../vision/raster";
import type { GrayImage } from "./gray-image";

/** One line of print, cut out as dark text on a light ground. */
export type TextLine = GrayImage & {
  x: number;
  y: number;
  characters: number;
  /** The same line with what is printed just before and after it. */
  wider: GrayImage;
};

type Box = { left: number; top: number; right: number; bottom: number };

/** Faint print needs a low value. A high one parts clear print from the artwork it touches. */
const CONTRASTS = [24, 60];
const MIN_HEIGHT_MM = 0.8;
const MAX_HEIGHT_MM = 3.2;
const MAX_LINES = 14;
/** Room for about two more characters at each end, as a multiple of their height. */
const WIDER = 1.5;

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
  const lines: TextLine[] = [];
  for (const contrast of CONTRASTS) {
    for (const sign of [1, -1]) {
      const ink = gray.map((value, p) => ((value - around[p]!) * sign > contrast ? 1 : 0));
      const characters = shapes(ink, width, height).filter((box) => isCharacter(box, pxPerMm));
      for (const boxes of group(characters)) {
        const line = cut(gray, width, height, boxes, sign > 0);
        if (!lines.some((other) => isSame(line, other))) lines.push(line);
      }
    }
  }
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

/** Found twice, at two contrasts. */
function isSame(a: TextLine, b: TextLine): boolean {
  const near = Math.min(a.height, b.height) * 0.3;
  return (
    Math.abs(a.x - b.x) < near &&
    Math.abs(a.y - b.y) < near &&
    Math.abs(a.x + a.width - b.x - b.width) < near &&
    Math.abs(a.height - b.height) < near
  );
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
  const top = Math.max(0, Math.min(...boxes.map((b) => b.top)) - pad);
  const bottom = Math.min(height, Math.max(...boxes.map((b) => b.bottom)) + pad);
  const between = (left: number, right: number) => {
    const x = Math.max(0, left);
    const image: GrayImage = {
      width: Math.min(width, right) - x,
      height: bottom - top,
      gray: new Uint8ClampedArray((Math.min(width, right) - x) * (bottom - top)),
    };
    for (let p = 0; p < image.gray.length; p++) {
      const column = p % image.width;
      const value = gray[(top + (p - column) / image.width) * width + x + column]!;
      image.gray[p] = lightText ? 255 - value : value;
    }
    return { x, image };
  };
  const left = Math.min(...boxes.map((b) => b.left)) - pad;
  const right = Math.max(...boxes.map((b) => b.right)) + pad;
  const { x, image } = between(left, right);
  const beside = Math.round(tallest * WIDER);
  const { image: wider } = between(left - beside, right + beside);
  return { x, y: top, ...image, wider, characters: boxes.length };
}
