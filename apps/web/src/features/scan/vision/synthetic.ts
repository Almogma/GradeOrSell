import { cardFormats, type CardFormatKey } from "./card-format";
import type { Borders } from "./centering";
import { Homography, type Quad } from "./geometry";
import { Raster, type Rgb } from "./raster";

/** Invented cards with known dimensions, for tests only. */
export type SyntheticCard = {
  format?: CardFormatKey;
  borders?: Borders;
  border?: Rgb;
  surface?: Rgb;
  /** Artwork to the edge, with no printed border. */
  fullArt?: boolean;
  /** Light spots at the top edge: start and length in millimetres. */
  topWear?: { from: number; length: number; depth: number }[];
  noise?: number;
  grain?: number;
};

export function paintPhoto(width: number, height: number, quad: Quad, card: SyntheticCard = {}) {
  const format = cardFormats[card.format ?? "standard"];
  const { widthMm, heightMm, cornerRadiusMm: radius } = format;
  const borders = card.borders ?? { top: 3, right: 3, bottom: 3, left: 3 };
  const border = card.border ?? [235, 200, 60];
  const surface = card.surface ?? [70, 74, 80];
  const toCard = Homography.fromRectangle(widthMm, heightMm, quad).inverse();
  const random = generator(7);
  const photo = new Raster(width, height);

  const colourAt = (x: number, y: number): Rgb => {
    const at = toCard.apply(x, y);
    const dx = Math.max(radius - at.x, at.x - (widthMm - radius), 0);
    const dy = Math.max(radius - at.y, at.y - (heightMm - radius), 0);
    const outside =
      at.x < 0 || at.y < 0 || at.x > widthMm || at.y > heightMm || Math.hypot(dx, dy) > radius;
    if (outside) {
      const wave = (card.grain ?? 0) * Math.sin(y / 9 + Math.sin(x / 70) * 3);
      return [surface[0] + wave, surface[1] + wave, surface[2] + wave];
    }
    if (card.topWear?.some((w) => at.y < w.depth && at.x >= w.from && at.x <= w.from + w.length)) {
      return [245, 243, 238];
    }
    const inBorder =
      at.x < borders.left ||
      at.y < borders.top ||
      at.x > widthMm - borders.right ||
      at.y > heightMm - borders.bottom;
    if (inBorder && !card.fullArt) return border;
    // Hard-edged shapes in several colours, as artwork has.
    const pick = (Math.floor(at.x / 4.3) * 5 + Math.floor(at.y / 3.7) * 3) % 4;
    return (
      [
        [30, 50, 120],
        [215, 60, 60],
        [60, 170, 110],
        [70, 30, 90],
      ] as const
    )[pick as 0 | 1 | 2 | 3];
  };

  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      let sum = [0, 0, 0];
      for (const [sx, sy] of [
        [0.25, 0.25],
        [0.75, 0.25],
        [0.25, 0.75],
        [0.75, 0.75],
      ] as const) {
        const c = colourAt(x + sx, y + sy);
        sum = [sum[0]! + c[0] / 4, sum[1]! + c[1] / 4, sum[2]! + c[2] / 4];
      }
      const noise = (random() - 0.5) * 2 * (card.noise ?? 4);
      const o = (y * width + x) * 4;
      photo.data.set([sum[0]! + noise, sum[1]! + noise, sum[2]! + noise, 255], o);
    }
  }
  return photo;
}

function generator(seed: number) {
  let state = seed;
  return () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 2 ** 32;
  };
}

/** A soft photo: a box blur, repeated, is close to a lens out of focus. */
export function blur(image: Raster, radius: number): Raster {
  let source = image;
  for (const [dx, dy] of [
    [1, 0],
    [0, 1],
  ] as const) {
    const out = new Raster(image.width, image.height);
    for (let y = 0; y < image.height; y++) {
      for (let x = 0; x < image.width; x++) {
        const sum = [0, 0, 0];
        for (let k = -radius; k <= radius; k++) {
          const sx = Math.min(Math.max(x + dx * k, 0), image.width - 1);
          const sy = Math.min(Math.max(y + dy * k, 0), image.height - 1);
          const i = (sy * image.width + sx) * 4;
          for (let c = 0; c < 3; c++) sum[c]! += source.data[i + c]!;
        }
        const n = 2 * radius + 1;
        out.data.set([sum[0]! / n, sum[1]! / n, sum[2]! / n, 255], (y * image.width + x) * 4);
      }
    }
    source = out;
  }
  return source;
}
