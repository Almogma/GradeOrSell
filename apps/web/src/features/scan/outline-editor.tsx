"use client";

import { useTranslations } from "next-intl";
import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { Button } from "@/components/ui/button";
import { RasterCanvas } from "./raster-canvas";
import type { ScreenPhoto } from "./use-scan";
import { isConvex, scaleQuad, turnHalf, type Point, type Quad } from "./vision/geometry";

const corners = ["topLeft", "topRight", "bottomRight", "bottomLeft"] as const;
/** Photo pixels shown across the magnifier. */
const LOUPE = 90;

/** Four draggable corners over the photo, with a magnifier because a finger hides them. */
export function OutlineEditor({
  photo,
  quad: initial,
  onConfirm,
}: {
  photo: ScreenPhoto;
  quad: Quad;
  onConfirm: (quad: Quad) => void;
}) {
  const t = useTranslations("scan");
  const { image, scale } = photo;
  const [quad, setQuad] = useState(() => scaleQuad(initial, scale));
  const [active, setActive] = useState<number | null>(null);
  const frame = useRef<HTMLDivElement>(null);
  const valid = isConvex(quad);

  const place = (index: number, point: Point) => {
    const inside = {
      x: Math.min(Math.max(point.x, 0), image.width),
      y: Math.min(Math.max(point.y, 0), image.height),
    };
    setQuad((old) => old.map((p, i) => (i === index ? inside : p)) as unknown as Quad);
  };
  const drag = (index: number) => (event: PointerEvent) => {
    if (!event.currentTarget.hasPointerCapture(event.pointerId) || !frame.current) return;
    const box = frame.current.getBoundingClientRect();
    place(index, {
      x: ((event.clientX - box.left) / box.width) * image.width,
      y: ((event.clientY - box.top) / box.height) * image.height,
    });
  };
  const nudge = (index: number) => (event: KeyboardEvent) => {
    const step = event.shiftKey ? 10 : 1;
    const move = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    }[event.key];
    if (!move) return;
    event.preventDefault();
    place(index, { x: quad[index]!.x + move[0]!, y: quad[index]!.y + move[1]! });
  };
  const point = active === null ? null : quad[active]!;

  return (
    <div className="grid gap-4">
      <div ref={frame} dir="ltr" className="relative touch-none select-none">
        <RasterCanvas pixels={image} label={t("yourPhoto")} className="block w-full rounded-md" />
        <svg
          viewBox={`0 0 ${image.width} ${image.height}`}
          className="absolute inset-0 size-full"
          aria-hidden="true"
        >
          <polygon
            points={quad.map((p) => `${p.x},${p.y}`).join(" ")}
            fill="none"
            stroke="#ffffff"
            strokeWidth={4}
            vectorEffect="non-scaling-stroke"
          />
          <polygon
            points={quad.map((p) => `${p.x},${p.y}`).join(" ")}
            fill="none"
            stroke={valid ? "#2340d9" : "#ad2318"}
            strokeWidth={2}
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        {quad.map((p, index) => (
          <button
            key={corners[index]}
            type="button"
            aria-label={t(`corners.${corners[index]!}`)}
            aria-describedby="corner-help"
            onPointerDown={(event) => {
              event.currentTarget.setPointerCapture(event.pointerId);
              setActive(index);
            }}
            onPointerMove={drag(index)}
            onFocus={() => setActive(index)}
            onBlur={() => setActive(null)}
            onKeyDown={nudge(index)}
            style={{
              left: `${(p.x / image.width) * 100}%`,
              top: `${(p.y / image.height) * 100}%`,
            }}
            className="absolute grid size-control -translate-1/2 place-items-center rounded-full"
          >
            <span className="size-5 rounded-full border-2 border-white bg-[#2340d9]/40 shadow" />
          </button>
        ))}
        {point && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-2 size-28 overflow-hidden rounded-full border-2 border-white shadow-2xl"
            style={point.x < image.width / 2 ? { right: 8 } : { left: 8 }}
          >
            <RasterCanvas
              pixels={image}
              area={{ x: point.x - LOUPE / 2, y: point.y - LOUPE / 2, width: LOUPE, height: LOUPE }}
              label=""
              className="size-full bg-[#0c0f15]"
            />
            <span className="absolute inset-x-0 top-1/2 h-px bg-[#2340d9]" />
            <span className="absolute inset-y-0 left-1/2 w-px bg-[#2340d9]" />
          </div>
        )}
      </div>
      <p id="corner-help" className="text-sm text-muted">
        {t("cornerHelp")}
      </p>
      <div className="flex flex-wrap gap-3">
        <Button disabled={!valid} onClick={() => onConfirm(scaleQuad(quad, 1 / scale))}>
          {t("measure")}
        </Button>
        <Button variant="secondary" onClick={() => setQuad(turnHalf(quad))}>
          {t("upsideDown")}
        </Button>
      </div>
    </div>
  );
}
