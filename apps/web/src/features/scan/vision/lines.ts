import type { CardFormat } from "./card-format";
import {
  cornersOfLines,
  isConvex,
  orderPortrait,
  quadArea,
  shapeError,
  type Point,
  type Quad,
} from "./geometry";
import { type Raster } from "./raster";

/** Strength and direction of the steepest colour change at every pixel. */
export type Edges = {
  width: number;
  height: number;
  strength: Float32Array;
  /** Unit vector across the edge, from dark to light. */
  dx: Float32Array;
  dy: Float32Array;
};

export function findEdges(image: Raster): Edges {
  const { width, height, data } = image;
  const strength = new Float32Array(width * height);
  const dx = new Float32Array(width * height);
  const dy = new Float32Array(width * height);
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const p = y * width + x;
      for (let channel = 0; channel < 3; channel++) {
        const at = (ox: number, oy: number) => data[(p + ox + oy * width) * 4 + channel]!;
        const right = at(1, -1) + 2 * at(1, 0) + at(1, 1);
        const left = at(-1, -1) + 2 * at(-1, 0) + at(-1, 1);
        const below = at(-1, 1) + 2 * at(0, 1) + at(1, 1);
        const above = at(-1, -1) + 2 * at(0, -1) + at(1, -1);
        const gx = (right - left) / 4;
        const gy = (below - above) / 4;
        const size = Math.hypot(gx, gy);
        if (size > strength[p]!) {
          strength[p] = size;
          dx[p] = gx / size;
          dy[p] = gy / size;
        }
      }
    }
  }
  return { width, height, strength, dx, dy };
}

/** A straight line: every point (x, y) on it has x * nx + y * ny = distance. */
type Line = { angle: number; nx: number; ny: number; distance: number };

const ANGLES = 180;
/** Above this, a stronger edge counts no more, so that artwork does not outvote a faint border. */
const FULL_STRENGTH = 24;
const LEAST_STRENGTH = 6;
const MAX_LINES = 44;

/** The straight lines with the most edge along them (a Hough transform). */
export function straightLines({ width, height, strength, dx, dy }: Edges): Line[] {
  const reach = Math.ceil(Math.hypot(width, height));
  const distances = 2 * reach + 1;
  const votes = new Float32Array(ANGLES * distances);
  const cos = Array.from({ length: ANGLES }, (_, a) => Math.cos((a * Math.PI) / ANGLES));
  const sin = Array.from({ length: ANGLES }, (_, a) => Math.sin((a * Math.PI) / ANGLES));
  for (let p = 0; p < strength.length; p++) {
    const s = strength[p]!;
    if (s < LEAST_STRENGTH) continue;
    const x = p % width;
    const y = (p - x) / width;
    const facing = Math.round((Math.atan2(dy[p]!, dx[p]!) / Math.PI) * ANGLES);
    const weight = Math.min(1, s / FULL_STRENGTH);
    for (let turn = -3; turn <= 3; turn++) {
      const a = (facing + turn + 2 * ANGLES) % ANGLES;
      const d = Math.round(x * cos[a]! + y * sin[a]!) + reach;
      votes[a * distances + d]! += weight;
    }
  }
  const least = Math.min(width, height) * 0.12;
  const peaks: { a: number; d: number; votes: number }[] = [];
  for (let a = 0; a < ANGLES; a++) {
    for (let d = 1; d < distances - 1; d++) {
      const v = votes[a * distances + d]!;
      if (v < least) continue;
      if (v < votes[a * distances + d - 1]! || v < votes[a * distances + d + 1]!) continue;
      peaks.push({ a, d, votes: v });
    }
  }
  peaks.sort((a, b) => b.votes - a.votes);
  const lines: Line[] = [];
  for (const { a, d } of peaks) {
    if (lines.length === MAX_LINES) break;
    const line = { angle: a, nx: cos[a]!, ny: sin[a]!, distance: d - reach };
    if (!lines.some((other) => alike(line, other, width, height))) lines.push(line);
  }
  return lines;
}

/** Nearly the same line within the picture. */
function alike(a: Line, b: Line, width: number, height: number): boolean {
  const turn = Math.abs(a.angle - b.angle);
  if (Math.min(turn, ANGLES - turn) > 3) return false;
  const sign = turn > ANGLES / 2 ? -1 : 1;
  const offset = (line: Line) => line.distance - (line.nx * width + line.ny * height) / 2;
  return Math.abs(offset(a) - sign * offset(b)) < 2.5;
}

/** Card-shaped quadrilaterals made of straight lines, those with the most edge first. */
export function outlinesFromLines(edges: Edges, format: CardFormat, limit: number): Quad[] {
  const { width, height } = edges;
  const lines = straightLines(edges);
  const pairs: [Line, Line][] = [];
  lines.forEach((a, i) => {
    for (const b of lines.slice(i + 1)) {
      const turn = Math.abs(a.angle - b.angle);
      if (Math.min(turn, ANGLES - turn) <= 14) pairs.push([a, b]);
    }
  });
  const found: { quad: Quad; score: number }[] = [];
  pairs.forEach(([a, b], i) => {
    for (const [c, d] of pairs.slice(i + 1)) {
      const turn = Math.abs(a.angle - c.angle);
      if (Math.abs(turn - ANGLES / 2) > 20) continue;
      const corners = cornersOfLines([a, c, b, d].map(ends));
      if (!corners) continue;
      const margin = 0.02 * width;
      if (
        corners.some(
          ({ x, y }) => x < -margin || y < -margin || x > width + margin || y > height + margin,
        )
      ) {
        continue;
      }
      const quad = orderPortrait(corners);
      if (!isConvex(quad)) continue;
      const area = quadArea(quad);
      if (area < width * height * 0.06) continue;
      const error = shapeError(edges, quad, format);
      if (error > 0.08) continue;
      const support = quad.map((from, side) => edgeAlong(edges, from, quad[(side + 1) % 4]!));
      const weakest = Math.min(...support);
      if (weakest < 0.3) continue;
      const mean = support.reduce((sum, value) => sum + value, 0) / 4;
      found.push({ quad, score: weakest + mean - 3 * error });
    }
  });
  found.sort((a, b) => b.score - a.score);
  const chosen: Quad[] = [];
  for (const { quad } of found) {
    if (chosen.length === limit) break;
    const near = chosen.some((other) =>
      other.every((p, i) => Math.hypot(p.x - quad[i]!.x, p.y - quad[i]!.y) < 4),
    );
    if (!near) chosen.push(quad);
  }
  return chosen;
}

function ends({ nx, ny, distance }: Line): [Point, Point] {
  const at = { x: nx * distance, y: ny * distance };
  return [
    { x: at.x - ny * 1000, y: at.y + nx * 1000 },
    { x: at.x + ny * 1000, y: at.y - nx * 1000 },
  ];
}

const SAMPLES = 40;

/** Share of a side with an edge in the direction of the side. */
export function edgeAlong(edges: Edges, from: Point, to: Point): number {
  const { width, height, strength, dx, dy } = edges;
  const length = Math.hypot(to.x - from.x, to.y - from.y) || 1;
  const nx = (to.y - from.y) / length;
  const ny = -(to.x - from.x) / length;
  let hits = 0;
  for (let i = 0; i < SAMPLES; i++) {
    const t = 0.1 + (0.8 * i) / (SAMPLES - 1);
    const x = from.x + (to.x - from.x) * t;
    const y = from.y + (to.y - from.y) * t;
    for (let k = -1.5; k <= 1.5; k += 0.75) {
      const px = Math.round(x + nx * k);
      const py = Math.round(y + ny * k);
      if (px < 1 || py < 1 || px >= width - 1 || py >= height - 1) continue;
      const p = py * width + px;
      if (strength[p]! >= LEAST_STRENGTH && Math.abs(dx[p]! * nx + dy[p]! * ny) > 0.92) {
        hits++;
        break;
      }
    }
  }
  return hits / SAMPLES;
}
