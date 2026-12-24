import { describe, expect, it } from "vitest";
import type { Quad } from "./geometry";
import { Raster } from "./raster";
import { blur, paintPhoto } from "./synthetic";
import { inspector, level, scan, size, upright } from "./test-photos";

describe("photo quality", () => {
  it("accepts a sharp, evenly lit photo", () => {
    expect(scan(upright, {}).quality.every((finding) => finding.level === "good")).toBe(true);
  });

  it("notices blur", () => {
    expect(
      level(
        scan(upright, {}, (photo) => blur(photo, 7)),
        "focus",
      ),
    ).not.toBe("good");
  });

  it("notices darkness", () => {
    const darken = (photo: Raster) =>
      new Raster(
        photo.width,
        photo.height,
        photo.data.map((v, i) => (i % 4 === 3 ? v : v / 5)),
      );
    const result = inspector.inspect(darken(paintPhoto(...size, upright)), "standard", upright);
    expect(result?.quality.find((finding) => finding.check === "light")?.level).toBe("bad");
  });

  it("notices a reflection", () => {
    const flash = (photo: Raster) => {
      for (let y = 600; y < 900; y++) {
        for (let x = 500; x < 800; x++)
          photo.data.fill(255, (y * photo.width + x) * 4, (y * photo.width + x) * 4 + 3);
      }
      return photo;
    };
    expect(level(scan(upright, {}, flash), "glare")).toBe("bad");
  });

  it("notices a steep angle and a distant card", () => {
    const steep: Quad = [
      { x: 330, y: 200 },
      { x: 970, y: 200 },
      { x: 1130, y: 1400 },
      { x: 170, y: 1400 },
    ];
    const photo = paintPhoto(...size, steep);
    const angled = inspector.inspect(photo, "standard", steep);
    expect(angled?.quality.find((finding) => finding.check === "angle")?.level).toBe("bad");
    const far: Quad = [
      { x: 500, y: 500 },
      { x: 815, y: 500 },
      { x: 815, y: 940 },
      { x: 500, y: 940 },
    ];
    expect(level(scan(far, {}), "detail")).toBe("bad");
  });
});
