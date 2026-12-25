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
import { SurfaceCardLocator } from "./locate";
import { paintPhoto, type SyntheticCard } from "./synthetic";
import { size, tilted, upright } from "./test-photos";

const worstCorner = (a: Quad, b: Quad) => Math.max(...a.map((p, i) => distance(p, b[i]!)));

describe("geometry", () => {
  it("maps rectangle corners onto the quad", () => {
    const map = Homography.fromRectangle(63, 88, tilted);
    expect(distance(map.apply(0, 0), tilted[0])).toBeLessThan(1e-6);
    expect(distance(map.apply(63, 88), tilted[2])).toBeLessThan(1e-6);
    expect(distance(map.apply(0, 88), tilted[3])).toBeLessThan(1e-6);
    const there = map.apply(20, 70);
    expect(distance(map.inverse().apply(there.x, there.y), { x: 20, y: 70 })).toBeLessThan(1e-6);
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
  const locator = new SurfaceCardLocator();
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

  it("rejects an object that is not shaped like a card", () => {
    const square: Quad = [
      { x: 200, y: 200 },
      { x: 900, y: 200 },
      { x: 900, y: 900 },
      { x: 200, y: 900 },
    ];
    expect(locator.locate(paintPhoto(...size, square), cardFormats.standard)).toBeNull();
  });
});
