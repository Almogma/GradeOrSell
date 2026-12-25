"use client";

import { useTranslations } from "next-intl";
import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { cn } from "@/lib/cn";
import { RasterCanvas } from "./raster-canvas";
import type { Reading } from "./use-scan";
import { cardFormats } from "./vision/card-format";
import { sides, type Borders, type Side } from "./vision/centering";

const LIMIT_MM = 15;

/** The flattened card with its four border lines, which a person can correct. */
export function BorderEditor({
  reading,
  borders,
  known,
  onMove,
}: {
  reading: Reading;
  borders: Borders;
  /** Lines that were measured or placed. The rest are only a starting point. */
  known: Record<Side, boolean>;
  onMove: (side: Side, widthMm: number) => void;
}) {
  const t = useTranslations("scan");
  const frame = useRef<HTMLDivElement>(null);
  const { widthMm, heightMm } = cardFormats[reading.format];
  const set = (side: Side, value: number) =>
    onMove(side, Math.round(Math.min(Math.max(value, 0), LIMIT_MM) * 20) / 20);

  const drag = (side: Side) => (event: PointerEvent) => {
    if (!event.currentTarget.hasPointerCapture(event.pointerId) || !frame.current) return;
    const box = frame.current.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * widthMm;
    const y = ((event.clientY - box.top) / box.height) * heightMm;
    set(side, { left: x, right: widthMm - x, top: y, bottom: heightMm - y }[side]);
  };
  const nudge = (side: Side) => (event: KeyboardEvent) => {
    const inward = { left: "ArrowRight", right: "ArrowLeft", top: "ArrowDown", bottom: "ArrowUp" };
    const outward = { left: "ArrowLeft", right: "ArrowRight", top: "ArrowUp", bottom: "ArrowDown" };
    const direction = event.key === inward[side] ? 1 : event.key === outward[side] ? -1 : 0;
    if (!direction) return;
    event.preventDefault();
    set(side, borders[side] + direction * (event.shiftKey ? 0.5 : 0.05));
  };

  return (
    <div ref={frame} dir="ltr" className="relative touch-pan-y overflow-hidden rounded-[4.5%/3.2%]">
      <RasterCanvas pixels={reading.card} label={t("flattened")} className="block w-full" />
      {sides.map((side) => {
        const upright = side === "left" || side === "right";
        const position = `${(borders[side] / (upright ? widthMm : heightMm)) * 100}%`;
        return (
          <div
            key={side}
            role="slider"
            tabIndex={0}
            aria-label={t(`borderLine.${side}`)}
            aria-orientation={upright ? "horizontal" : "vertical"}
            aria-valuemin={0}
            aria-valuemax={LIMIT_MM}
            aria-valuenow={Number(borders[side].toFixed(2))}
            aria-valuetext={t("millimetres", { value: borders[side].toFixed(2) })}
            onPointerDown={(event) => event.currentTarget.setPointerCapture(event.pointerId)}
            onPointerMove={drag(side)}
            onKeyDown={nudge(side)}
            style={{ [side]: position }}
            className={cn(
              "absolute grid touch-none place-items-center",
              upright ? "inset-y-0 w-7 cursor-ew-resize" : "inset-x-0 h-7 cursor-ns-resize",
              {
                left: "-translate-x-1/2",
                right: "translate-x-1/2",
                top: "-translate-y-1/2",
                bottom: "translate-y-1/2",
              }[side],
            )}
          >
            <span
              className={cn(
                "shadow-[0_0_0_1px_#ffffffb3]",
                upright ? "h-full w-px" : "h-px w-full",
                known[side] ? "bg-[#2340d9]" : "bg-[#ad2318] opacity-60",
              )}
            />
          </div>
        );
      })}
    </div>
  );
}
