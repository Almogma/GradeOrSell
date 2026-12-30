import { describe, expect, it } from "vitest";
import { Raster } from "../vision/raster";
import { redraw, stretchContrast, type GrayImage } from "./gray-image";
import { readCardNumbers } from "./read-numbers";
import { findTextLines } from "./text-lines";

const PX_PER_MM = 20;

/** A card with a row of dark bars where the number is, the first of them beside dark artwork. */
function cardWithNumber(bars: number, artworkBeside = false): Raster {
  const card = new Raster(63 * PX_PER_MM, 88 * PX_PER_MM);
  const paint = (x: number, y: number, width: number, height: number, value: number) => {
    for (let row = y; row < y + height; row++) {
      const start = row * card.width + x;
      card.data.fill(value, start * 4, (start + width) * 4);
    }
  };
  paint(0, 0, card.width, card.height, 230);
  if (artworkBeside) paint(100, 1600, 108, 80, 195);
  for (let i = 0; i < bars; i++) paint(200 + i * 26, 1620, 14, 32, 30);
  return card;
}

describe("findTextLines", () => {
  it("finds a row of print once, and shows what is beside it", () => {
    const lines = findTextLines(cardWithNumber(7), PX_PER_MM, 11).filter((l) => l.characters > 3);
    expect(lines).toHaveLength(1);
    expect(lines[0]!.characters).toBe(7);
    expect(lines[0]!.wider.width).toBeGreaterThan(lines[0]!.width + 60);
    expect(lines[0]!.wider.height).toBe(lines[0]!.height);
  });

  it("parts clear print from fainter artwork that it touches", () => {
    const lines = findTextLines(cardWithNumber(7, true), PX_PER_MM, 11);
    expect(Math.max(...lines.map((line) => line.characters))).toBe(7);
  });
});

describe("readCardNumbers", () => {
  it("reads a line again only when it holds digits", async () => {
    const seen: GrayImage[] = [];
    const read = (text: string) =>
      readCardNumbers(cardWithNumber(7), PX_PER_MM, async (line) => {
        seen.push(line);
        return text;
      });
    expect(await read("Illustrator")).toEqual([]);
    const lines = seen.length;
    expect(await read("OP05-119")).toEqual(["OP05-119"]);
    expect(seen.length - lines).toBe(4 * lines);
  });
});

describe("gray images", () => {
  const slanted: GrayImage = { width: 40, height: 20, gray: new Uint8ClampedArray(800).fill(200) };
  for (let y = 0; y < 20; y++) {
    const x = y * 40 + Math.round(20 + (10 - y) * 0.2);
    slanted.gray.fill(100, x, x + 2);
  }

  it("uprights italics", () => {
    const { gray } = redraw(slanted, 1, 0.2);
    const columns = Array.from({ length: 20 }, (_, y) => {
      const row = [...gray.slice(y * 40, y * 40 + 40)];
      return row.indexOf(Math.min(...row));
    });
    expect(Math.max(...columns) - Math.min(...columns)).toBeLessThanOrEqual(1);
  });

  it("stretches faint print over the whole range", () => {
    const { gray } = stretchContrast(slanted);
    expect([Math.min(...gray), Math.max(...gray)]).toEqual([0, 255]);
  });
});
