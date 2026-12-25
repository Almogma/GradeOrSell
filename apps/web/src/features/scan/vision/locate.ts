import {
  aspectRatio,
  cross,
  fitLine,
  Homography,
  intersect,
  isConvex,
  lerp,
  orderPortrait,
  scaleQuad,
  sideLengths,
  type Point,
  type Quad,
} from "./geometry";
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

/**
 * Finds a card lying on a surface: learn the surface from the rim of the photo, take what
 * differs from it, then move each side onto the strongest nearby straight edge.
 */
export class SurfaceCardLocator implements CardLocator {
  constructor(
    private readonly workingSize = 480,
    /** Off for live preview, where speed matters more than a fraction of a pixel. */
    private readonly fullResolution = true,
  ) {}

  locate(photo: Raster, format: CardFormat): Location | null {
    const { image: small, scale } = photo.fitWithin(this.workingSize);
    const surface = learnSurface(small);
    let best: Location | null = null;
    for (const tolerance of [14, 24, 40, 64]) {
      const mask = differsFromSurface(small, surface, tolerance);
      const rough = roughQuad(mask, small.width, small.height);
      if (!rough) continue;
      const maskImage = maskToRaster(mask, small.width, small.height);
      const long = Math.max(...sideLengths(rough));
      const outline = snapToEdges(maskImage, rough, long * 0.045, 100);
      if (!outline) continue;
      const snapped = snapToEdges(small, outline.quad, long * 0.015, MIN_EDGE_STEP);
      if (!snapped) continue;
      const candidate = {
        quad: snapped.quad,
        confidence: snapped.confidence * shapeScore(snapped.quad, format),
      };
      if (!best || candidate.confidence > best.confidence) best = candidate;
    }
    if (!best || best.confidence < 0.35) return null;

    let quad = scaleQuad(orderPortrait(best.quad), 1 / scale);
    let confidence = best.confidence;
    if (this.fullResolution && scale < 1) {
      const long = Math.max(...sideLengths(quad));
      const fine = snapToEdges(photo, quad, Math.max(long * 0.006, 3 / scale), MIN_EDGE_STEP);
      if (fine) {
        quad = fine.quad;
        confidence = fine.confidence * shapeScore(fine.quad, format);
      }
    }
    if (this.fullResolution && hasSquareCorners(photo, quad, format)) {
      confidence = Math.min(confidence, 0.5);
    }
    return { quad, confidence };
  }
}

/**
 * Cards have rounded corners, so the surface shows just inside each corner of the outline.
 * Where it does not, the outline probably follows the printed frame, which happens when a
 * light border lies on a light surface.
 */
function hasSquareCorners(photo: Raster, quad: Quad, format: CardFormat): boolean {
  const { widthMm, heightMm, cornerRadiusMm } = format;
  const map = Homography.fromRectangle(widthMm, heightMm, quad);
  const inside = cornerRadiusMm * 0.14;
  const filled = [
    [0, 0, 1, 1],
    [widthMm, 0, -1, 1],
    [widthMm, heightMm, -1, -1],
    [0, heightMm, 1, -1],
  ].filter(([x, y, dx, dy]) => {
    const colourAt = (mm: number) => {
      const p = map.apply(x! + dx! * mm, y! + dy! * mm);
      return photo.sample(p.x, p.y);
    };
    const corner = colourAt(inside);
    const surface = colourAt(-inside);
    const card = colourAt(cornerRadiusMm * 0.6);
    return colourDistance(corner, card) < colourDistance(corner, surface);
  });
  return filled.length >= 3;
}

/** Full marks near the format's proportions, none for a shape that is not a card. */
function shapeScore(quad: Quad, format: CardFormat): number {
  if (!isConvex(orderPortrait(quad))) return 0;
  const ratio = aspectRatio(orderPortrait(quad)) / (format.widthMm / format.heightMm);
  const error = Math.abs(Math.log(ratio));
  return error < 0.06 ? 1 : Math.max(0, 1 - (error - 0.06) / 0.14);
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

function quadArea([a, b, c, d]: Quad): number {
  return (Math.abs(cross(a, b, c)) + Math.abs(cross(a, c, d))) / 2;
}

function maskToRaster(mask: Uint8Array, width: number, height: number): Raster {
  const image = new Raster(width, height);
  mask.forEach((on, p) => image.data.fill(on ? 255 : 0, p * 4, p * 4 + 3));
  return image;
}

/**
 * Move every side to the straight edge nearest to it. Reading from the outside in and
 * taking the first strong step prefers the card's edge to the printed frame inside it.
 */
export function snapToEdges(
  image: Raster,
  quad: Quad,
  reach: number,
  minStep: number,
): Location | null {
  const lines: [Point, Point][] = [];
  let confidence = 1;
  const middle = lerp(lerp(quad[0], quad[2], 0.5), lerp(quad[1], quad[3], 0.5), 0.5);
  for (let side = 0; side < 4; side++) {
    const a = quad[side]!;
    const b = quad[(side + 1) % 4]!;
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    if (length < 8) return null;
    let normal = { x: (b.y - a.y) / length, y: -(b.x - a.x) / length };
    if ((middle.x - a.x) * normal.x + (middle.y - a.y) * normal.y > 0) {
      normal = { x: -normal.x, y: -normal.y };
    }
    const samples: { t: number; offset: number }[] = [];
    for (let i = 0; i < SAMPLES_PER_SIDE; i++) {
      const t = SIDE_MARGIN + ((1 - 2 * SIDE_MARGIN) * i) / (SAMPLES_PER_SIDE - 1);
      const offset = firstStrongStep(image, lerp(a, b, t), normal, reach, minStep);
      if (offset !== null) samples.push({ t, offset });
    }
    const tolerance = Math.max(0.8, reach * 0.12);
    const fit = fitLine(samples, SAMPLES_PER_SIDE, tolerance, reach * 2);
    if (!fit) return null;
    confidence = Math.min(confidence, fit.support);
    const move = (p: Point, offset: number) => ({
      x: p.x + normal.x * offset,
      y: p.y + normal.y * offset,
    });
    lines.push([move(a, fit.offset), move(b, fit.offset + fit.slope)]);
  }
  const corner = (first: number, second: number) => intersect(...lines[first]!, ...lines[second]!);
  const corners = [corner(3, 0), corner(0, 1), corner(1, 2), corner(2, 3)];
  if (corners.some((p) => p === null)) return null;
  return { quad: corners as unknown as Quad, confidence };
}

/** Distance along the normal, positive outwards, of the outermost clear colour step. */
function firstStrongStep(
  image: Raster,
  at: Point,
  normal: Point,
  reach: number,
  minStep: number,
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
    colours.push(image.sample(x, y));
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
