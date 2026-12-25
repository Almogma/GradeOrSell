import { Homography, type Quad } from "./geometry";

export type Rgb = readonly [number, number, number];

export const luma = (r: number, g: number, b: number) => 0.299 * r + 0.587 * g + 0.114 * b;

/** Largest difference on one channel. Cheap, and equally sensitive to every hue. */
export const colourDistance = (a: Rgb, b: Rgb) =>
  Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]), Math.abs(a[2] - b[2]));

/** An RGBA image in memory. Has no link to the DOM, so it works in workers and in tests. */
export class Raster {
  constructor(
    readonly width: number,
    readonly height: number,
    readonly data: Uint8ClampedArray<ArrayBuffer> = new Uint8ClampedArray(width * height * 4),
  ) {
    if (data.length !== width * height * 4) throw new RangeError("Raster size mismatch");
  }

  /** Bilinear colour at a continuous position; positions outside use the nearest pixel. */
  sample(x: number, y: number): [number, number, number] {
    const { width, height, data } = this;
    const px = Math.min(Math.max(x - 0.5, 0), width - 1);
    const py = Math.min(Math.max(y - 0.5, 0), height - 1);
    const x0 = Math.floor(px);
    const y0 = Math.floor(py);
    const x1 = Math.min(x0 + 1, width - 1);
    const y1 = Math.min(y0 + 1, height - 1);
    const fx = px - x0;
    const fy = py - y0;
    const a = (y0 * width + x0) * 4;
    const b = (y0 * width + x1) * 4;
    const c = (y1 * width + x0) * 4;
    const d = (y1 * width + x1) * 4;
    const mix = (k: number) =>
      (data[a + k]! * (1 - fx) + data[b + k]! * fx) * (1 - fy) +
      (data[c + k]! * (1 - fx) + data[d + k]! * fx) * fy;
    return [mix(0), mix(1), mix(2)];
  }

  contains(x: number, y: number): boolean {
    return x >= 0 && y >= 0 && x <= this.width && y <= this.height;
  }

  /** Shrink by averaging, so no detail is skipped. Never enlarges. */
  fitWithin(longSide: number): { image: Raster; scale: number } {
    const scale = longSide / Math.max(this.width, this.height);
    if (scale >= 1) return { image: this, scale: 1 };
    const width = Math.max(1, Math.round(this.width * scale));
    const height = Math.max(1, Math.round(this.height * scale));
    const out = new Raster(width, height);
    for (let y = 0; y < height; y++) {
      const top = Math.floor((y * this.height) / height);
      const bottom = Math.max(top + 1, Math.floor(((y + 1) * this.height) / height));
      for (let x = 0; x < width; x++) {
        const left = Math.floor((x * this.width) / width);
        const right = Math.max(left + 1, Math.floor(((x + 1) * this.width) / width));
        let r = 0;
        let g = 0;
        let b = 0;
        for (let sy = top; sy < bottom; sy++) {
          for (let i = (sy * this.width + left) * 4, sx = left; sx < right; sx++, i += 4) {
            r += this.data[i]!;
            g += this.data[i + 1]!;
            b += this.data[i + 2]!;
          }
        }
        const count = (bottom - top) * (right - left);
        const o = (y * width + x) * 4;
        out.data[o] = r / count;
        out.data[o + 1] = g / count;
        out.data[o + 2] = b / count;
        out.data[o + 3] = 255;
      }
    }
    return { image: out, scale };
  }

  /** Flatten the area inside the quad into an upright rectangle. */
  rectify(quad: Quad, width: number, height: number): Raster {
    const map = Homography.fromRectangle(width, height, quad);
    const out = new Raster(width, height);
    // Four samples per pixel, because the photo usually has more detail than the output.
    // Written out rather than built on sample(): this loop runs nine million times.
    const { data } = this;
    const lastX = this.width - 1;
    const lastY = this.height - 1;
    const sum = [0, 0, 0];
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        sum[0] = sum[1] = sum[2] = 0;
        for (let s = 0; s < 4; s++) {
          const p = map.apply(x + (s & 1 ? 0.75 : 0.25), y + (s & 2 ? 0.75 : 0.25));
          const px = Math.min(Math.max(p.x - 0.5, 0), lastX);
          const py = Math.min(Math.max(p.y - 0.5, 0), lastY);
          const x0 = Math.floor(px);
          const y0 = Math.floor(py);
          const right = x0 < lastX ? 4 : 0;
          const down = y0 < lastY ? this.width * 4 : 0;
          const fx = px - x0;
          const fy = py - y0;
          const i = (y0 * this.width + x0) * 4;
          for (let c = 0; c < 3; c++) {
            const k = i + c;
            sum[c]! +=
              (data[k]! * (1 - fx) + data[k + right]! * fx) * (1 - fy) +
              (data[k + down]! * (1 - fx) + data[k + down + right]! * fx) * fy;
          }
        }
        const o = (y * width + x) * 4;
        out.data[o] = sum[0]! / 4;
        out.data[o + 1] = sum[1]! / 4;
        out.data[o + 2] = sum[2]! / 4;
        out.data[o + 3] = 255;
      }
    }
    return out;
  }

  toLuma(): Float32Array<ArrayBuffer> {
    const out = new Float32Array(this.width * this.height);
    for (let i = 0, p = 0; p < out.length; i += 4, p++) {
      out[p] = luma(this.data[i]!, this.data[i + 1]!, this.data[i + 2]!);
    }
    return out;
  }
}
