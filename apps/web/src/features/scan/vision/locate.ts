import {
  cross,
  fitLine,
  Homography,
  isConvex,
  lerp,
  orderPortrait,
  scaleQuad,
  sideLengths,
  type Point,
  type Quad,
  cornersOfLines,
  quadArea,
  shapeError,
} from "./geometry";
import { edgeAlong, findEdges, outlinesFromLines, type Edges } from "./lines";
import type { CardFormat } from "./card-format";
import { colourDistance, Raster, type Rgb } from "./raster";

export type Location = {
  quad: Quad;
  /** 0 to 1: how much of the weakest side follows a visible straight edge. */
  confidence: number;
};

export interface CardLocator {
  /** Null means that no outline was good enough to propose. */
  locate(photo: Raster, format: CardFormat): Location | null;
}

const SAMPLES_PER_SIDE = 56;
/** Sides are measured away from the ends, because card corners are rounded. */
const SIDE_MARGIN = 0.12;
const MIN_EDGE_STEP = 9;
/** Proportions further from a card than this belong to something else. */
const WORST_SHAPE = 0.12;
/** A side with an edge along this much of it needs no second method. */
const CLEAR = 0.8;
/** Below this, an outline is not worth proposing. */
const LEAST_CONFIDENCE = 0.35;
/** For an outline whose exact edges could not be followed. */
const UNCHECKED = 0.4;

/**
 * Finds a card in a photo. Two methods propose outlines: one learns the surface and takes what
 * differs from it, the other looks for straight lines. The proposal most like a card wins.
 */
export class CardOutlineLocator implements CardLocator {
  constructor(
    private readonly workingSize = 480,
    /** Off for live preview, where speed matters more than a fraction of a pixel. */
    private readonly fullResolution = true,
  ) {}

  locate(photo: Raster, format: CardFormat): Location | null {
    const { image: small, scale } = photo.fitWithin(this.workingSize);
    const edges = findEdges(small);
    const best = (proposals: Quad[]) => mostLikeACard(proposals, edges, photo, scale, format);
    let found = best(outlinesFromSurface(small));
    // Lines take longer, so a live preview only looks for them when the surface is unclear.
    if (this.fullResolution || !found || found.confidence < CLEAR) {
      const fromLines = outlinesFromLines(edges, format, 12).map(
        (quad) => snapToEdges(small, quad, 3, MIN_EDGE_STEP)?.quad ?? quad,
      );
      const other = best(fromLines);
      if (other && (!found || other.score > found.score)) found = other;
    }
    if (!found) return null;

    let { quad, confidence } = found;
    if (this.fullResolution && scale < 1) {
      const fine = snapFinely(photo, quad, format, 3 / scale);
      if (fine) quad = fine.quad;
      // Without a fine edge the card was still seen, so the person is asked to check it.
      confidence = Math.min(confidence, fine?.confidence ?? UNCHECKED);
    }
    if (this.fullResolution) {
      quad = moveOffPrintedFrame(photo, quad, format);
      quad = moveIntoSleeve(photo, quad, format);
      if (
        shapeError(photo, quad, format) > SUSPICIOUS_SHAPE ||
        sidesOnPrintedFrame(photo, quad, format).length > 0
      ) {
        confidence = Math.min(confidence, 0.5);
      }
    }
    return confidence < LEAST_CONFIDENCE ? null : { quad, confidence };
  }
}

/** Ways to follow an edge, the most exact first. */
const FINE_STEPS = [
  { size: Infinity, smoothMm: 0 },
  // Averaging along the edge helps against noise and against patterns printed at the edge.
  { size: Infinity, smoothMm: 0.4 },
  // In a soft photo an edge is wider than what is looked at in full resolution.
  { size: 1100, smoothMm: 0.4 },
  { size: 750, smoothMm: 0 },
];

/** Follows the edges in as much detail as the photo has. */
function snapFinely(
  photo: Raster,
  quad: Quad,
  format: CardFormat,
  leastReach: number,
): Location | null {
  let best: Location | null = null;
  for (const { size, smoothMm } of FINE_STEPS) {
    const { image, scale } = photo.fitWithin(size);
    const start = scaleQuad(quad, scale);
    const long = Math.max(...sideLengths(start));
    const reach = Math.max(long * 0.006, leastReach * scale);
    const smooth = (smoothMm * long) / format.heightMm;
    const found = snapToEdges(image, start, reach, MIN_EDGE_STEP, smooth);
    if (!found || found.confidence <= (best?.confidence ?? LEAST_CONFIDENCE)) continue;
    best = { quad: scaleQuad(found.quad, 1 / scale), confidence: found.confidence };
    if (best.confidence >= CLEAR) break;
  }
  return best;
}

/** The proposal most like a card. Proposals are in pixels of the photo times `scale`. */
function mostLikeACard(
  proposals: Quad[],
  edges: Edges,
  photo: Raster,
  scale: number,
  format: CardFormat,
): (Location & { score: number }) | null {
  let best: (Location & { score: number }) | null = null;
  for (const proposal of proposals.map(orderPortrait)) {
    if (!isConvex(proposal)) continue;
    const quad = scaleQuad(proposal, 1 / scale);
    const error = shapeError(photo, quad, format);
    if (error > WORST_SHAPE) continue;
    const support = sidesOf(proposal).map(({ from, to }) => edgeAlong(edges, from, to));
    const weakest = Math.min(...support);
    const score =
      (weakest + support.reduce((sum, value) => sum + value, 0) / 4) / 2 -
      5 * error -
      0.08 * filledCorners(photo, quad, format).filter(Boolean).length +
      // The upper or lower half of a card can have the proportions of a card on its side.
      0.4 * Math.log(quadArea(quad) / (photo.width * photo.height));
    if (!best || score > best.score) best = { quad, score, confidence: weakest };
  }
  return best;
}

/** Outlines of the largest thing that is not the surface around it. */
function outlinesFromSurface(small: Raster): Quad[] {
  const surface = learnSurface(small);
  return [14, 24, 40, 64].flatMap((tolerance) => {
    const mask = differsFromSurface(small, surface, tolerance);
    const rough = roughQuad(mask, small.width, small.height);
    if (!rough) return [];
    const maskImage = maskToRaster(mask, small.width, small.height);
    const long = Math.max(...sideLengths(rough));
    const outline = snapToEdges(maskImage, rough, long * 0.045, 100);
    if (!outline) return [];
    const snapped = snapToEdges(small, outline.quad, long * 0.015, MIN_EDGE_STEP);
    return snapped ? [snapped.quad] : [];
  });
}

/**
 * Sides that probably follow the printed frame instead of the card's edge, which happens
 * when a light border lies on a light surface. Cards have rounded corners, so the surface
 * shows just inside each corner of a true outline. Here it shows at neither end of a side.
 */
function sidesOnPrintedFrame(photo: Raster, quad: Quad, format: CardFormat): number[] {
  const filled = filledCorners(photo, quad, format);
  return [0, 1, 2, 3].filter((side) => filled[side] && filled[(side + 1) % 4]);
}

/** For each corner, whether the card fills it, so that it is not the rounded one of a card. */
function filledCorners(photo: Raster, quad: Quad, format: CardFormat): boolean[] {
  const { widthMm, heightMm, cornerRadiusMm } = format;
  const map = Homography.fromRectangle(widthMm, heightMm, quad);
  const inside = cornerRadiusMm * 0.14;
  return (
    [
      [0, 0, 1, 1],
      [widthMm, 0, -1, 1],
      [widthMm, heightMm, -1, -1],
      [0, heightMm, 1, -1],
    ] as const
  ).map(([x, y, dx, dy]) => {
    const colourAt = (mm: number) => {
      const p = map.apply(x + dx * mm, y + dy * mm);
      return photo.sample(p.x, p.y);
    };
    const corner = colourAt(inside);
    const surface = colourAt(-inside);
    const card = colourAt(cornerRadiusMm * 0.6);
    return colourDistance(corner, card) < colourDistance(corner, surface);
  });
}

/**
 * How far outside a printed frame the edge of the card can be. Beyond the usual border, the
 * outermost edge may be that of a sleeve or a hard case.
 */
const FRAME_TO_EDGE_MM = { near: 0.8, usual: 3.6, far: 5.5 };
/** A white border on a light table differs from it by little more than this. */
const FAINT_STEP = 3;
/** A border differs from what lies around the card by more than this, a clear sleeve by less. */
const BOLD_STEP = 45;
/** The proportions are this far off when one side follows the frame of a usual border. */
const SUSPICIOUS_SHAPE = 0.025;

/** On average, the edge of a clear sleeve hardly changes the colour of the surface. */
const SLEEVE_STEP = 10;

type SideChoice = { line: SideLine; cost: number };

/**
 * Looks outside every side for another edge, and moves the sides that make the outline more
 * like a card. A light border on a light surface leaves the frame as the first clear edge, and
 * a gold border in a hard case can have a clearer edge inside it than around it.
 */
function moveOffPrintedFrame(photo: Raster, found: Quad, format: CardFormat): Quad {
  const pxPerMm = sideLengths(found)[0] / format.widthMm;
  const edgeOutside = (line: SideLine, farMm: number) => {
    const start = moveLine(line, ((FRAME_TO_EDGE_MM.near + farMm) / 2) * pxPerMm);
    const reach = ((farMm - FRAME_TO_EDGE_MM.near) / 2) * pxPerMm;
    const edge = snapSide(photo, start, reach, FAINT_STEP, 0.3 * pxPerMm);
    return edge && edge.support >= 0.6 ? edge : null;
  };
  const isBold = (edge: { line: SideLine; support: number }) =>
    edge.support >= 0.8 && stepAcross(photo, edge.line, pxPerMm) > BOLD_STEP;
  const filled = filledCorners(photo, found, format);
  const choices = sidesOf(found).map((line, side) => {
    const options: SideChoice[] = [{ line, cost: 0 }];
    // A side that ends in a rounded corner at both ends is at the edge already.
    const mayBeFrame = filled[side] || filled[(side + 1) % 4];
    const near = mayBeFrame ? edgeOutside(line, FRAME_TO_EDGE_MM.usual) : null;
    if (near && isBold(near)) options.push({ line: near.line, cost: -0.008 });
    const far = edgeOutside(line, FRAME_TO_EDGE_MM.far);
    // Moving a side needs a reason, because a sleeve has edges outside the card too.
    if (far) options.push({ line: far.line, cost: 0.001 });
    return options;
  });
  let best = found;
  let least = Infinity;
  for (const sides of combinations(choices)) {
    const quad = cornersOf(sides.map((side) => side.line));
    if (!quad) continue;
    const cost =
      shapeError(photo, quad, format) +
      sides.reduce((sum, side) => sum + side.cost, 0) +
      0.01 * sidesOnPrintedFrame(photo, quad, format).length;
    if (cost < least) [best, least] = [quad, cost];
  }
  return best;
}

/** How far inside the edge of a sleeve or a hard case the card can be. */
const SLEEVE_TO_CARD_MM = [
  [0.8, 4],
  [2.5, 8],
] as const;

/**
 * Looks inside sides that are faint, as those of a clear sleeve are, for the bold edge of the
 * card itself. A printed frame is bold too, but unlike a card it has no rounded corners.
 */
export function moveIntoSleeve(photo: Raster, found: Quad, format: CardFormat): Quad {
  const pxPerMm = sideLengths(found)[0] / format.widthMm;
  const choices = sidesOf(found).map((line) => {
    const step = stepAcross(photo, line, pxPerMm);
    const options: SideChoice[] = [{ line, cost: 0 }];
    for (const [near, far] of SLEEVE_TO_CARD_MM) {
      const start = moveLine(line, (-(near + far) / 2) * pxPerMm);
      const edge = snapSide(photo, start, ((far - near) / 2) * pxPerMm, FAINT_STEP, 0.3 * pxPerMm);
      if (!edge || edge.support < 0.8) continue;
      const inner = stepAcross(photo, edge.line, pxPerMm);
      if (inner <= BOLD_STEP || inner < 2 * step) continue;
      // The edge of a white border on a light table is faint too, but not this faint. There, the
      // proportions must get clearly better.
      options.push({ line: edge.line, cost: step < SLEEVE_STEP ? -0.008 : 0.002 });
    }
    return options;
  });
  let best = found;
  let least = shapeError(photo, found, format);
  for (const sides of combinations(choices)) {
    const quad = cornersOf(sides.map((side) => side.line));
    if (!quad || filledCorners(photo, quad, format).some(Boolean)) continue;
    const cost = shapeError(photo, quad, format) + sides.reduce((sum, side) => sum + side.cost, 0);
    if (cost < least) [best, least] = [quad, cost];
  }
  return best;
}

function combinations<T>(choices: T[][]): T[][] {
  return choices.reduce<T[][]>(
    (all, options) => all.flatMap((start) => options.map((option) => [...start, option])),
    [[]],
  );
}

/**
 * Difference between the mean colours along both sides of a line, half a millimetre from it.
 * Means, so that a rough surface such as a carpet does not count as different from itself.
 */
function stepAcross(photo: Raster, line: SideLine, pxPerMm: number): number {
  const colourAlong = (mm: number): Rgb => {
    const sum: [number, number, number] = [0, 0, 0];
    for (let i = 0; i < SAMPLES_PER_SIDE; i++) {
      const at = lerp(
        line.from,
        line.to,
        SIDE_MARGIN + ((1 - 2 * SIDE_MARGIN) * i) / SAMPLES_PER_SIDE,
      );
      const by = mm * pxPerMm;
      const colour = photo.sample(at.x + line.normal.x * by, at.y + line.normal.y * by);
      for (const channel of [0, 1, 2] as const) sum[channel] += colour[channel] / SAMPLES_PER_SIDE;
    }
    return sum;
  };
  return colourDistance(colourAlong(-0.5), colourAlong(0.5));
}

/** The few colours that make up the rim of the photo, and how much each varies. */
function learnSurface(image: Raster): { colour: Rgb; spread: number }[] {
  const { width, height, data } = image;
  const rim = Math.max(2, Math.round(Math.min(width, height) * 0.025));
  const pixels: Rgb[] = [];
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (x >= rim && x < width - rim && y >= rim && y < height - rim) continue;
      const i = (y * width + x) * 4;
      pixels.push([data[i]!, data[i + 1]!, data[i + 2]!]);
    }
  }
  const byBrightness = [...pixels].sort((a, b) => a[0] + a[1] + a[2] - b[0] - b[1] - b[2]);
  let centres = [0.15, 0.5, 0.85].map((q) => byBrightness[Math.floor(q * pixels.length)]!);
  let clusters = centres.map((colour) => ({ colour, spread: 0, count: 0 }));
  for (let round = 0; round < 6; round++) {
    const sums = centres.map(() => [0, 0, 0, 0, 0] as [number, number, number, number, number]);
    for (const p of pixels) {
      let nearest = 0;
      let least = Infinity;
      centres.forEach((c, i) => {
        const d = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2;
        if (d < least) [nearest, least] = [i, d];
      });
      const sum = sums[nearest]!;
      sum[0] += p[0];
      sum[1] += p[1];
      sum[2] += p[2];
      sum[3] += least;
      sum[4]++;
    }
    clusters = sums.map((s, i) => ({
      colour: s[4] ? [s[0] / s[4], s[1] / s[4], s[2] / s[4]] : centres[i]!,
      spread: s[4] ? Math.sqrt(s[3] / s[4]) : 0,
      count: s[4],
    }));
    centres = clusters.map((c) => c.colour);
  }
  // A tiny cluster is more likely something at the edge of the photo than the surface.
  return clusters.filter((c) => c.count > pixels.length * 0.06);
}

function differsFromSurface(
  image: Raster,
  surface: { colour: Rgb; spread: number }[],
  tolerance: number,
): Uint8Array {
  const { width, height, data } = image;
  const mask = new Uint8Array(width * height);
  for (let p = 0, i = 0; p < mask.length; p++, i += 4) {
    const differs = surface.every(({ colour, spread }) => {
      const d = Math.hypot(
        data[i]! - colour[0],
        data[i + 1]! - colour[1],
        data[i + 2]! - colour[2],
      );
      return d > tolerance + 1.5 * spread;
    });
    if (differs) mask[p] = 1;
  }
  return open(mask, width, height);
}

/** Erode then dilate, which removes specks and thin bridges. */
function open(mask: Uint8Array, width: number, height: number): Uint8Array {
  const filter = (source: Uint8Array, keep: number) => {
    const out = new Uint8Array(source.length);
    for (let y = 1; y < height - 1; y++) {
      for (let x = 1; x < width - 1; x++) {
        const p = y * width + x;
        const sum =
          source[p]! + source[p - 1]! + source[p + 1]! + source[p - width]! + source[p + width]!;
        if (sum >= keep) out[p] = 1;
      }
    }
    return out;
  };
  return filter(filter(mask, 5), 1);
}

/** Corners of the largest connected area, or null when none could be a card. */
function roughQuad(mask: Uint8Array, width: number, height: number): Quad | null {
  const labels = new Int32Array(mask.length);
  const stack: number[] = [];
  let label = 0;
  let best = { label: 0, size: 0 };
  for (let start = 0; start < mask.length; start++) {
    if (!mask[start] || labels[start]) continue;
    label++;
    let size = 0;
    labels[start] = label;
    stack.push(start);
    while (stack.length) {
      const p = stack.pop()!;
      size++;
      const x = p % width;
      const visit = (q: number) => {
        if (q >= 0 && q < mask.length && mask[q] && !labels[q]) {
          labels[q] = label;
          stack.push(q);
        }
      };
      if (x > 0) visit(p - 1);
      if (x < width - 1) visit(p + 1);
      visit(p - width);
      visit(p + width);
    }
    if (size > best.size) best = { label, size };
  }

  const rim: Point[] = [];
  for (let y = 0; y < height; y++) {
    let first = -1;
    let last = -1;
    for (let x = 0; x < width; x++) {
      if (labels[y * width + x] === best.label && best.size) {
        if (first < 0) first = x;
        last = x;
      }
    }
    if (first >= 0) {
      rim.push({ x: first, y }, { x: last + 1, y }, { x: first, y: y + 1 });
      rim.push({ x: last + 1, y: y + 1 });
    }
  }
  const outline = convexHull(rim);
  if (outline.length < 4) return null;
  const quad = largestQuad(outline);
  if (!quad) return null;
  const area = quadArea(quad);
  return area > width * height * 0.06 && area < width * height * 0.97 ? quad : null;
}

function convexHull(points: Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
  const half = (list: Point[]) => {
    const chain: Point[] = [];
    for (const p of list) {
      while (chain.length > 1 && cross(chain[chain.length - 2]!, chain[chain.length - 1]!, p) <= 0)
        chain.pop();
      chain.push(p);
    }
    chain.pop();
    return chain;
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

/** The quadrilateral with the largest area whose corners are on the hull. */
function largestQuad(hull: Point[]): Quad | null {
  let best: Quad | null = null;
  let bestArea = 0;
  for (let i = 0; i < hull.length; i++) {
    for (let j = i + 2; j < hull.length; j++) {
      const a = hull[i]!;
      const c = hull[j]!;
      const far = (from: number, to: number) => {
        let point: Point | null = null;
        let height = 0;
        for (let k = from; k < to; k++) {
          const p = hull[k % hull.length]!;
          const h = Math.abs(cross(a, c, p));
          if (h > height) [point, height] = [p, h];
        }
        return { point, height };
      };
      const b = far(i + 1, j);
      const d = far(j + 1, i + hull.length);
      if (b.point && d.point && b.height + d.height > bestArea) {
        bestArea = b.height + d.height;
        best = [a, b.point, c, d.point];
      }
    }
  }
  return best;
}

function maskToRaster(mask: Uint8Array, width: number, height: number): Raster {
  const image = new Raster(width, height);
  mask.forEach((on, p) => image.data.fill(on ? 255 : 0, p * 4, p * 4 + 3));
  return image;
}

/** A side of the outline, with the direction that leads away from the card. */
type SideLine = { from: Point; to: Point; normal: Point };

function sidesOf(quad: Quad): SideLine[] {
  const middle = lerp(lerp(quad[0], quad[2], 0.5), lerp(quad[1], quad[3], 0.5), 0.5);
  return quad.map((from, side) => {
    const to = quad[(side + 1) % 4]!;
    const length = Math.hypot(to.x - from.x, to.y - from.y) || 1;
    const normal = { x: (to.y - from.y) / length, y: -(to.x - from.x) / length };
    const inwards = (middle.x - from.x) * normal.x + (middle.y - from.y) * normal.y > 0;
    return { from, to, normal: inwards ? { x: -normal.x, y: -normal.y } : normal };
  });
}

/** Moves the ends of a line outwards by the given distances. */
function moveLine(
  { from, to, normal }: SideLine,
  distance: number,
  distanceAtEnd = distance,
): SideLine {
  const move = (p: Point, by: number) => ({ x: p.x + normal.x * by, y: p.y + normal.y * by });
  return { from: move(from, distance), to: move(to, distanceAtEnd), normal };
}

const cornersOf = (lines: SideLine[]) =>
  cornersOfLines(lines.map(({ from, to }) => [from, to] as const));

/**
 * Move every side to the straight edge nearest to it. Reading from the outside in and
 * taking the first strong step prefers the card's edge to the printed frame inside it.
 */
export function snapToEdges(
  image: Raster,
  quad: Quad,
  reach: number,
  minStep: number,
  smooth = 0,
): Location | null {
  if (Math.min(...sideLengths(quad)) < 8) return null;
  const snapped = sidesOf(quad).map((line) => snapSide(image, line, reach, minStep, smooth));
  if (snapped.some((side) => side === null)) return null;
  const corners = cornersOf(snapped.map((side) => side!.line));
  if (!corners) return null;
  return { quad: corners, confidence: Math.min(...snapped.map((side) => side!.support)) };
}

/**
 * The straight edge within `reach` of a line, and the share of the line that follows it.
 * `smooth` averages that many pixels to both sides along the line, for an edge that is
 * fainter than the noise of the photo.
 */
function snapSide(
  image: Raster,
  line: SideLine,
  reach: number,
  minStep: number,
  smooth = 0,
): { line: SideLine; support: number } | null {
  const samples: { t: number; offset: number }[] = [];
  for (let i = 0; i < SAMPLES_PER_SIDE; i++) {
    const t = SIDE_MARGIN + ((1 - 2 * SIDE_MARGIN) * i) / (SAMPLES_PER_SIDE - 1);
    const at = lerp(line.from, line.to, t);
    const offset = firstStrongStep(image, at, line.normal, reach, minStep, Math.round(smooth));
    if (offset !== null) samples.push({ t, offset });
  }
  const tolerance = Math.max(0.8, reach * 0.12);
  const fit = fitLine(samples, SAMPLES_PER_SIDE, tolerance, reach * 2);
  if (!fit) return null;
  return { line: moveLine(line, fit.offset, fit.offset + fit.slope), support: fit.support };
}

/** Distance along the normal, positive outwards, of the outermost clear colour step. */
function firstStrongStep(
  image: Raster,
  at: Point,
  normal: Point,
  reach: number,
  minStep: number,
  smooth: number,
): number | null {
  const window = 2;
  const count = Math.ceil(reach) + window + 1;
  const colours: Rgb[] = [];
  // From the outside inwards, one pixel at a time.
  for (let k = count; k >= -count; k--) {
    const x = at.x + normal.x * k;
    const y = at.y + normal.y * k;
    if (!image.contains(x, y)) {
      // Leaving the photo is not an edge of the card.
      colours.length = 0;
      continue;
    }
    colours.push(meanAlong(image, x, y, normal, smooth));
  }
  const steps: number[] = [];
  for (let i = window; i <= colours.length - window; i++) {
    let step = 0;
    for (let channel = 0; channel < 3; channel++) {
      let before = 0;
      let after = 0;
      for (let k = 1; k <= window; k++) {
        before += colours[i - k]![channel]!;
        after += colours[i + k - 1]![channel]!;
      }
      step = Math.max(step, Math.abs(before - after) / window);
    }
    steps.push(step);
  }
  const strongest = Math.max(0, ...steps);
  if (strongest < minStep) return null;
  // colours[last] lies at -count, so index i lies at (last - i) - count.
  const last = colours.length - 1;
  for (let s = 0; s < steps.length; s++) {
    const here = steps[s]!;
    const previous = steps[s - 1] ?? 0;
    const next = steps[s + 1] ?? 0;
    if (here < strongest * 0.55 || here < previous || here < next) continue;
    const curve = previous - 2 * here + next;
    const nudge = curve < 0 ? (0.5 * (previous - next)) / curve : 0;
    // The step sits between two samples, half a pixel outside the inner one.
    const index = s + window + nudge - 0.5;
    return last - index - count;
  }
  return null;
}

/** Mean colour of the pixels beside a point, across the normal. */
function meanAlong(image: Raster, x: number, y: number, normal: Point, reach: number): Rgb {
  if (reach === 0) return image.sample(x, y);
  const sum: [number, number, number] = [0, 0, 0];
  for (let k = -reach; k <= reach; k++) {
    const colour = image.sample(x - normal.y * k, y + normal.x * k);
    for (const channel of [0, 1, 2] as const) sum[channel] += colour[channel];
  }
  const count = 2 * reach + 1;
  return [sum[0] / count, sum[1] / count, sum[2] / count];
}
