"use client";

import { useEffect, useRef, type ComponentProps } from "react";
import type { Pixels } from "./protocol";

type Area = { x: number; y: number; width: number; height: number };

/** Draws pixels, or one area of them, at their own resolution. CSS sets the size. */
export function RasterCanvas({
  pixels,
  area,
  label,
  ...props
}: { pixels: Pixels; area?: Area; label: string } & Omit<ComponentProps<"canvas">, "role">) {
  const ref = useRef<HTMLCanvasElement>(null);
  const x = Math.round(area?.x ?? 0);
  const y = Math.round(area?.y ?? 0);
  const width = Math.round(area?.width ?? pixels.width);
  const height = Math.round(area?.height ?? pixels.height);
  useEffect(() => {
    const context = ref.current?.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, width, height);
    const image = new ImageData(pixels.data, pixels.width, pixels.height);
    context.putImageData(image, -x, -y);
  }, [pixels, x, y, width, height]);
  return (
    <canvas ref={ref} width={width} height={height} role="img" aria-label={label} {...props} />
  );
}
