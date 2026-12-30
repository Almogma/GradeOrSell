/** A picture of print: brightness from 0 to 255, row by row. */
export type GrayImage = {
  width: number;
  height: number;
  gray: Uint8ClampedArray<ArrayBuffer>;
};

/** Brightness between pixels. Outside the picture its edge goes on. */
function sample({ width, height, gray }: GrayImage, x: number, y: number): number {
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const at = (column: number, row: number) =>
    gray[
      Math.max(0, Math.min(height - 1, row)) * width + Math.max(0, Math.min(width - 1, column))
    ]!;
  const upper = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * (x - x0);
  const lower = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * (x - x0);
  return upper + (lower - upper) * (y - y0);
}

/** Enlarges print, and pushes its top to the left by `slant` times the height to upright italics. */
export function redraw(image: GrayImage, scale: number, slant = 0): GrayImage {
  const width = Math.round(image.width * scale);
  const height = Math.round(image.height * scale);
  const gray = new Uint8ClampedArray(width * height);
  for (let y = 0; y < height; y++) {
    const sourceY = (y + 0.5) / scale - 0.5;
    const shift = (image.height / 2 - sourceY) * slant;
    for (let x = 0; x < width; x++) {
      gray[y * width + x] = sample(image, (x + 0.5) / scale - 0.5 + shift, sourceY);
    }
  }
  return { width, height, gray };
}

/** Uses the whole range from black to white, for faint print. */
export function stretchContrast(image: GrayImage): GrayImage {
  const sorted = [...image.gray].sort((a, b) => a - b);
  const dark = sorted[Math.floor(sorted.length * 0.03)] ?? 0;
  const light = sorted[Math.floor(sorted.length * 0.9)] ?? 255;
  const range = Math.max(1, light - dark);
  return { ...image, gray: image.gray.map((value) => ((value - dark) / range) * 255) };
}
