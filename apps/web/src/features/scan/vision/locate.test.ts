import { describe, expect, it } from "vitest";
import { cardFormats } from "./card-format";
import {
  aspectRatio,
  distance,
  fitLine,
  Homography,
  orderPortrait,
  turnHalf,
  type Quad,
} from "./geometry";
import { CardOutlineLocator, moveIntoSleeve } from "./locate";
import type { Raster, Rgb } from "./raster";
import { paintPhoto, type SyntheticCard } from "./synthetic";
import { size, tilted, upright } from "./test-photos";

const smaller: Quad = [
  { x: 330, y: 350 },
  { x: 960, y: 350 },
  { x: 960, y: 1230 },
  { x: 330, y: 1230 },
];

const worstCorner = (a: Quad, b: Quad) => Math.max(...a.map((p, i) => distance(p, b[i]!)));

/** Light from one side, so the surface and the card are not one colour each. */
function lightFromRight(photo: Raster): Raster {
  photo.data.forEach((value, i) => {
    if (i % 4 < 3) photo.data[i] = value * (0.75 + (0.3 * ((i >> 2) % photo.width)) / photo.width);
  });
  return photo;
}

/** A clear sleeve around the card, a little lighter than the surface. */
function inSleeve(photo: Raster, [{ x: left, y: top }, , end]: Quad, margin: number): Raster {
  for (let y = top - margin; y < end.y + margin; y++) {
    for (let x = left - margin; x < end.x + margin; x++) {
      if (x >= left && x < end.x && y >= top && y < end.y) continue;
      const i = (y * photo.width + x) * 4;
      for (const channel of [0, 1, 2]) photo.data[i + channel]! += 5;
    }
  }
  return photo;
}

describe("geometry", () => {
  it("maps rectangle corners onto the quad", () => {
    const map = Homography.fromRectangle(63, 88, tilted);
    expect(distance(map.apply(0, 0), tilted[0])).toBeLessThan(1e-6);
    expect(distance(map.apply(63, 88), tilted[2])).toBeLessThan(1e-6);
    expect(distance(map.apply(0, 88), tilted[3])).toBeLessThan(1e-6);
    const there = map.apply(20, 70);
    expect(distance(map.inverse().apply(there.x, there.y), { x: 20, y: 70 })).toBeLessThan(1e-6);
  });

  it("sees through tilt when it knows the camera", () => {
    // A 63 x 88 card, its far end 30 degrees down, seen by a camera of 1500 pixels.
    const seen = ([x, y]: readonly [number, number]) => {
      const depth = 110 + y * Math.sin(Math.PI / 6);
      return {
        x: 800 + (1500 * x) / depth,
        y: 1000 + (1500 * y * Math.cos(Math.PI / 6)) / depth,
      };
    };
    const quad: Quad = [seen([-31.5, -44]), seen([31.5, -44]), seen([31.5, 44]), seen([-31.5, 44])];
    const map = Homography.fromRectangle(63, 88, quad);
    expect(map.stretch({ x: 800, y: 1000 }, 1500)).toBeCloseTo(1, 5);
    expect(aspectRatio(quad) / (63 / 88)).toBeGreaterThan(1.08);
  });

  it("orders corners however they arrive, and stands a sideways card up", () => {
    const [a, b, c, d] = upright;
    expect(orderPortrait([c, a, d, b])).toEqual(upright);
    const sideways: Quad = [
      { x: 0, y: 0 },
      { x: 88, y: 0 },
      { x: 88, y: 63 },
      { x: 0, y: 63 },
    ];
    expect(aspectRatio(orderPortrait(sideways))).toBeCloseTo(63 / 88);
    expect(turnHalf(turnHalf(upright))).toEqual(upright);
  });

  it("fits a line through a majority and ignores the rest", () => {
    const samples = Array.from({ length: 40 }, (_, i) => ({
      t: i / 40,
      offset: i % 3 === 0 ? (i * 37) % 11 : 2 + 0.5 * (i / 40),
    }));
    const fit = fitLine(samples, 40, 0.05, 2);
    expect(fit?.offset).toBeCloseTo(2, 1);
    expect(fit?.slope).toBeCloseTo(0.5, 1);
  });
});

describe("finding the card", () => {
  const locator = new CardOutlineLocator();
  const surfaces: [string, SyntheticCard][] = [
    ["a plain dark surface", {}],
    ["a light surface", { surface: [225, 222, 215], border: [40, 70, 160] }],
    ["wood grain", { surface: [150, 105, 65], grain: 14, border: [30, 60, 140] }],
    ["a dark card on a dark surface", { surface: [70, 74, 80], border: [22, 22, 26] }],
  ];
  it.each(surfaces)("is exact to a tenth of a millimetre on %s", (_, card) => {
    const found = locator.locate(paintPhoto(...size, tilted, card), cardFormats.standard);
    expect(found?.confidence).toBeGreaterThan(0.7);
    // The card is about 16 pixels per millimetre here.
    expect(worstCorner(found!.quad, tilted)).toBeLessThan(1.6);
  });

  // Real white-bordered cards on a light table were outlined along their printed frame,
  // sometimes on one side only, which made that border look 2 mm too narrow.
  it.each<[string, Rgb]>([
    ["warm grey", [205, 200, 190]],
    ["off-white", [214, 212, 207]],
    ["pale wood", [214, 196, 168]],
  ])("follows the edge of a white border on a %s table, not the frame", (_, surface) => {
    const borders = { top: 2.5, right: 2.5, bottom: 2.5, left: 2.5 };
    const card: SyntheticCard = { surface, border: [240, 240, 238], borders };
    const photo = lightFromRight(paintPhoto(...size, tilted, card));
    const found = locator.locate(photo, cardFormats.standard);
    expect(worstCorner(found!.quad, tilted)).toBeLessThan(2.5);
  });

  it("keeps to the card when a sleeve makes edges around it", () => {
    const photo = inSleeve(paintPhoto(...size, upright, { border: [40, 70, 160] }), upright, 24);
    const found = locator.locate(photo, cardFormats.standard);
    expect(worstCorner(found!.quad, upright)).toBeLessThan(1.6);
  });

  it("moves from the edge of a sleeve to the card inside it", () => {
    const photo = inSleeve(paintPhoto(...size, smaller, { border: [40, 70, 160] }), smaller, 40);
    const [a, b, c, d] = smaller;
    const sleeve: Quad = [
      { x: a.x - 40, y: a.y - 40 },
      { x: b.x + 40, y: b.y - 40 },
      { x: c.x + 40, y: c.y + 40 },
      { x: d.x - 40, y: d.y + 40 },
    ];
    const moved = moveIntoSleeve(photo, sleeve, cardFormats.standard);
    expect(worstCorner(moved, smaller)).toBeLessThan(1.6);
  });

  it("does not move from the edge of a white border to the frame inside it", () => {
    const card: SyntheticCard = { surface: [214, 212, 207], border: [240, 240, 238] };
    const photo = paintPhoto(...size, tilted, card);
    expect(moveIntoSleeve(photo, tilted, cardFormats.standard)).toEqual(tilted);
  });

  // Together the two are the largest thing on the table, and that is not shaped like a card.
  it.each([
    ["beside", { left: 0.5, right: 1.3, top: 0.3, bottom: 0.8 }],
    ["below", { left: 0.2, right: 0.8, top: 0.5, bottom: 1.3 }],
  ])("finds a card by its straight sides when something touches it %s", (_, thing) => {
    const quad: Quad = [
      { x: 330, y: 330 },
      { x: 960, y: 310 },
      { x: 975, y: 1190 },
      { x: 340, y: 1200 },
    ];
    const photo = paintPhoto(...size, quad, { border: [40, 70, 160] });
    const onCard = Homography.fromRectangle(1, 1, quad).inverse();
    for (let y = 0; y < photo.height; y++) {
      for (let x = 0; x < photo.width; x++) {
        const at = onCard.apply(x, y);
        if (at.x > 0 && at.x < 1 && at.y > 0 && at.y < 1) continue;
        if (at.x < thing.left || at.x > thing.right) continue;
        if (at.y < thing.top || at.y > thing.bottom) continue;
        photo.data.set([190, 140, 110], (y * photo.width + x) * 4);
      }
    }
    const found = locator.locate(photo, cardFormats.standard);
    expect(found?.confidence).toBeGreaterThan(0.7);
    expect(worstCorner(found!.quad, quad)).toBeLessThan(1.6);
  });

  // Many cards in photos of listings were not found, because noise hid the edge up close.
  it("follows a faint edge in a noisy photo", () => {
    const photo = paintPhoto(...size, tilted, { border: [130, 135, 145], noise: 60 });
    const found = locator.locate(photo, cardFormats.standard);
    expect(found?.confidence).toBeGreaterThan(0.7);
    expect(worstCorner(found!.quad, tilted)).toBeLessThan(2);
  });

  it("doubts an outline that may be the printed frame of a card on a matching surface", () => {
    const white: SyntheticCard = { surface: [240, 240, 238], border: [240, 240, 238] };
    const found = locator.locate(paintPhoto(...size, tilted, white), cardFormats.standard);
    expect(found?.confidence ?? 0).toBeLessThanOrEqual(0.5);
  });

  it("finds nothing on an empty table", () => {
    const outside: Quad = [
      { x: -900, y: -900 },
      { x: -800, y: -900 },
      { x: -800, y: -760 },
      { x: -900, y: -760 },
    ];
    const photo = paintPhoto(600, 800, outside, { grain: 10 });
    expect(locator.locate(photo, cardFormats.standard)).toBeNull();
  });

  // A frame printed on it may still have the proportions of a card.
  it("rejects or doubts an object that is not shaped like a card", () => {
    const square: Quad = [
      { x: 200, y: 200 },
      { x: 900, y: 200 },
      { x: 900, y: 900 },
      { x: 200, y: 900 },
    ];
    const found = locator.locate(paintPhoto(...size, square), cardFormats.standard);
    expect(found?.confidence ?? 0).toBeLessThanOrEqual(0.5);
  });
});
