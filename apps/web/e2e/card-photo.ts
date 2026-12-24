import { paintPhoto, type SyntheticCard } from "../src/features/scan/vision/synthetic";
import type { Quad } from "../src/features/scan/vision/geometry";
import type { Raster } from "../src/features/scan/vision/raster";

/** An invented card with wider borders on the left and the top. */
export const card: SyntheticCard = {
  borders: { left: 3.6, right: 2.4, top: 3, bottom: 3 },
  border: [25, 45, 120],
  surface: [150, 150, 148],
  topWear: [{ from: 30, length: 1.5, depth: 0.5 }],
};

export const photoQuad: Quad = [
  { x: 150, y: 130 },
  { x: 1146, y: 104 },
  { x: 1170, y: 1510 },
  { x: 128, y: 1500 },
];

export const paintCard = () => paintPhoto(1300, 1640, photoQuad, card);

/** BMP needs no compression, so a test can write one without a library. */
export function toBmp({ width, height, data }: Raster): Buffer {
  const row = Math.ceil((width * 3) / 4) * 4;
  const file = Buffer.alloc(54 + row * height);
  file.write("BM");
  file.writeUInt32LE(file.length, 2);
  file.writeUInt32LE(54, 10);
  file.writeUInt32LE(40, 14);
  file.writeInt32LE(width, 18);
  file.writeInt32LE(height, 22);
  file.writeUInt16LE(1, 26);
  file.writeUInt16LE(24, 28);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const from = (y * width + x) * 4;
      const to = 54 + (height - 1 - y) * row + x * 3;
      file[to] = data[from + 2]!;
      file[to + 1] = data[from + 1]!;
      file[to + 2] = data[from]!;
    }
  }
  return file;
}

/** One still frame in the raw video format that Chromium accepts as a pretend camera. */
export function toY4m({ width, height, data }: Raster): Buffer {
  const at = (x: number, y: number, k: number) => data[(y * width + x) * 4 + k]!;
  const luma = Buffer.alloc(width * height);
  const cb = Buffer.alloc((width * height) / 4);
  const cr = Buffer.alloc((width * height) / 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const [r, g, b] = [at(x, y, 0), at(x, y, 1), at(x, y, 2)];
      luma[y * width + x] = 16 + 0.257 * r + 0.504 * g + 0.098 * b;
      if (x % 2 || y % 2) continue;
      const half = (y / 2) * (width / 2) + x / 2;
      cb[half] = 128 - 0.148 * r - 0.291 * g + 0.439 * b;
      cr[half] = 128 + 0.439 * r - 0.368 * g - 0.071 * b;
    }
  }
  const header = Buffer.from(`YUV4MPEG2 W${width} H${height} F10:1 Ip A1:1 C420jpeg\nFRAME\n`);
  return Buffer.concat([header, luma, cb, cr]);
}
