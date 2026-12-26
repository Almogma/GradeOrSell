/**
 * Plane geometry for card photos. Coordinates are continuous: pixel (0, 0) covers the
 * square from 0 to 1 on both axes, so its centre is at (0.5, 0.5).
 */
export type Point = { x: number; y: number };

/** Corners as they are on the card: top left, top right, bottom right, bottom left. */
export type Quad = readonly [Point, Point, Point, Point];

export const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);

export const lerp = (a: Point, b: Point, t: number): Point => ({
  x: a.x + (b.x - a.x) * t,
  y: a.y + (b.y - a.y) * t,
});

export function scaleQuad(quad: Quad, scale: number): Quad {
  return mapQuad(quad, (p) => ({ x: p.x * scale, y: p.y * scale }));
}

export function mapQuad(quad: Quad, change: (point: Point) => Point): Quad {
  return [change(quad[0]), change(quad[1]), change(quad[2]), change(quad[3])];
}

/** Lengths of the top, right, bottom and left sides. */
export function sideLengths([a, b, c, d]: Quad): [number, number, number, number] {
  return [distance(a, b), distance(b, c), distance(c, d), distance(d, a)];
}

/** Mean width divided by mean height, as it looks in the photo. */
export function aspectRatio(quad: Quad): number {
  const [top, right, bottom, left] = sideLengths(quad);
  return (top + bottom) / (left + right);
}

export function isConvex(quad: Quad): boolean {
  return quad.every((point, i) => {
    const next = quad[(i + 1) % 4]!;
    const after = quad[(i + 2) % 4]!;
    return cross(point, next, after) > 0;
  });
}

export function cross(o: Point, a: Point, b: Point): number {
  return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
}

/**
 * Put corners in reading order for a portrait card. A photo of a card lying on its side
 * is turned a quarter; a photograph cannot say which end is up, so the user may turn it.
 */
export function orderPortrait(points: Quad): Quad {
  const cx = points.reduce((sum, p) => sum + p.x, 0) / 4;
  const cy = points.reduce((sum, p) => sum + p.y, 0) / 4;
  const around = [...points].sort(
    (a, b) => Math.atan2(a.y - cy, a.x - cx) - Math.atan2(b.y - cy, b.x - cx),
  );
  const first = around.reduce(
    (best, p, i) => (p.x + p.y < around[best]!.x + around[best]!.y ? i : best),
    0,
  );
  const at = (i: number) => around[(first + i) % 4]!;
  const quad: Quad = [at(0), at(1), at(2), at(3)];
  return aspectRatio(quad) > 1 ? [quad[3], quad[0], quad[1], quad[2]] : quad;
}

export const turnHalf = ([a, b, c, d]: Quad): Quad => [c, d, a, b];

/** Where the infinite lines ab and cd meet, or null when they are parallel. */
export function intersect(a: Point, b: Point, c: Point, d: Point): Point | null {
  const denominator = (a.x - b.x) * (c.y - d.y) - (a.y - b.y) * (c.x - d.x);
  if (Math.abs(denominator) < 1e-9) return null;
  const ab = a.x * b.y - a.y * b.x;
  const cd = c.x * d.y - c.y * d.x;
  return {
    x: (ab * (c.x - d.x) - (a.x - b.x) * cd) / denominator,
    y: (ab * (c.y - d.y) - (a.y - b.y) * cd) / denominator,
  };
}

type Eight = [number, number, number, number, number, number, number, number];

/** A projective map of the plane, which is what a camera does to a flat card. */
export class Homography {
  private constructor(private readonly m: readonly number[]) {}

  /** The map that sends the rectangle (0, 0)-(width, height) onto the quad. */
  static fromRectangle(width: number, height: number, quad: Quad): Homography {
    const [p0, p1, p2, p3] = quad;
    const dx1 = p1.x - p2.x;
    const dx2 = p3.x - p2.x;
    const dy1 = p1.y - p2.y;
    const dy2 = p3.y - p2.y;
    const sx = p0.x - p1.x + p2.x - p3.x;
    const sy = p0.y - p1.y + p2.y - p3.y;
    const denominator = dx1 * dy2 - dx2 * dy1;
    const g = (sx * dy2 - dx2 * sy) / denominator;
    const h = (dx1 * sy - sx * dy1) / denominator;
    return new Homography([
      (p1.x - p0.x + g * p1.x) / width,
      (p3.x - p0.x + h * p3.x) / height,
      p0.x,
      (p1.y - p0.y + g * p1.y) / width,
      (p3.y - p0.y + h * p3.y) / height,
      p0.y,
      g / width,
      h / height,
    ]);
  }

  inverse(): Homography {
    const [a, b, c, d, e, f, g, h] = this.m as Eight;
    const scale = a * e - b * d;
    return new Homography([
      (e - f * h) / scale,
      (c * h - b) / scale,
      (b * f - c * e) / scale,
      (f * g - d) / scale,
      (a - c * g) / scale,
      (c * d - a * f) / scale,
      (d * h - e * g) / scale,
      (b * g - a * h) / scale,
    ]);
  }

  apply(x: number, y: number): Point {
    const [a, b, c, d, e, f, g, h] = this.m as Eight;
    const w = g * x + h * y + 1;
    return { x: (a * x + b * y + c) / w, y: (d * x + e * y + f) / w };
  }

  /**
   * How much wider the flat object is, compared with its height, than the rectangle this map
   * was made from. Tilt makes one direction look shorter; the camera's focal length in
   * pixels, and the middle of the picture, undo that.
   */
  stretch(middle: Point, focal: number): number {
    const [a, b, , d, e, , g, h] = this.m as Eight;
    const size = (x: number, y: number, w: number) =>
      Math.hypot((x - middle.x * w) / focal, (y - middle.y * w) / focal, w);
    return size(a, d, g) / size(b, e, h);
  }
}

export type LineFit = {
  /** Offset at t = 0 and change of offset per unit of t. */
  offset: number;
  slope: number;
  /** Share of all samples, including missing ones, that lie on the line. */
  support: number;
  /** Median distance of those samples from the line. */
  spread: number;
};

/**
 * Fit offset = a + b * t when many samples are wrong, as they are where artwork, glare or
 * a table pattern was mistaken for an edge. Every pair of samples proposes a line, the
 * proposal with the most agreement wins, and least squares polishes it.
 */
export function fitLine(
  samples: readonly { t: number; offset: number }[],
  total: number,
  tolerance: number,
  maxSlope: number,
): LineFit | null {
  if (samples.length < 3) return null;
  let best: { offset: number; slope: number; count: number } | null = null;
  for (let i = 0; i < samples.length; i++) {
    for (let j = i + 1; j < samples.length; j++) {
      const a = samples[i]!;
      const b = samples[j]!;
      if (a.t === b.t) continue;
      const slope = (b.offset - a.offset) / (b.t - a.t);
      if (Math.abs(slope) > maxSlope) continue;
      const offset = a.offset - slope * a.t;
      let count = 0;
      for (const s of samples) {
        if (Math.abs(s.offset - offset - slope * s.t) <= tolerance) count++;
      }
      if (!best || count > best.count) best = { offset, slope, count };
    }
  }
  if (!best || best.count < 3) return null;
  const { offset: a0, slope: b0 } = best;
  const inliers = samples.filter((s) => Math.abs(s.offset - a0 - b0 * s.t) <= tolerance);
  const n = inliers.length;
  const meanT = inliers.reduce((sum, s) => sum + s.t, 0) / n;
  const meanO = inliers.reduce((sum, s) => sum + s.offset, 0) / n;
  const varT = inliers.reduce((sum, s) => sum + (s.t - meanT) ** 2, 0);
  const slope =
    varT > 0
      ? inliers.reduce((sum, s) => sum + (s.t - meanT) * (s.offset - meanO), 0) / varT
      : best.slope;
  const offset = meanO - slope * meanT;
  return {
    offset,
    slope,
    support: n / total,
    spread: median(inliers.map((s) => Math.abs(s.offset - offset - slope * s.t))),
  };
}

export function median(values: readonly number[]): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle]! : (sorted[middle - 1]! + sorted[middle]!) / 2;
}

export function quadArea([a, b, c, d]: Quad): number {
  return (Math.abs(cross(a, b, c)) + Math.abs(cross(a, c, d))) / 2;
}

/** The quadrilateral whose sides lie on four lines, given in order around it. */
export function cornersOfLines(lines: readonly (readonly [Point, Point])[]): Quad | null {
  const corners = lines.map((line, side) => intersect(...lines[(side + 3) % 4]!, ...line));
  return corners.some((p) => p === null) ? null : (corners as unknown as Quad);
}

/**
 * The focal length of a phone's main camera, as a share of the longer side of its photo. In
 * a cropped photo this is wrong, which matters only when the card is also strongly tilted.
 */
const USUAL_FOCAL_LENGTH = 0.75;

/** How far the proportions are from those of a card, after allowing for tilt. */
export function shapeError(
  photo: { width: number; height: number },
  quad: Quad,
  card: { widthMm: number; heightMm: number },
): number {
  const map = Homography.fromRectangle(card.widthMm, card.heightMm, orderPortrait(quad));
  const middle = { x: photo.width / 2, y: photo.height / 2 };
  const focal = USUAL_FOCAL_LENGTH * Math.max(photo.width, photo.height);
  return Math.abs(Math.log(map.stretch(middle, focal)));
}
