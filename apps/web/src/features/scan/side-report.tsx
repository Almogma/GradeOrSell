"use client";

import { Check, RotateCcw, ScanLine, TriangleAlert } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import { BorderEditor } from "./border-editor";
import { RasterCanvas } from "./raster-canvas";
import type { Reading } from "./use-scan";
import { cardFormats } from "./vision/card-format";
import {
  centeringFrom,
  sides,
  type AxisCentering,
  type Borders,
  type Centering,
  type Side,
} from "./vision/centering";
import { centeringStandards, compareWithLimit, type CardSide } from "./vision/standards";

/** A line placed by hand is trusted to about this much. */
const HAND_ERROR_MM = 0.15;
const UNKNOWN_BORDER_MM = 3;

export function SideReport({
  side,
  reading,
  moved,
  onMoveBorder,
  onEditOutline,
  onRetake,
}: {
  side: CardSide;
  reading: Reading;
  moved: Partial<Borders>;
  onMoveBorder: (border: Side, widthMm: number) => void;
  onEditOutline: () => void;
  onRetake: () => void;
}) {
  const t = useTranslations("scan");
  const measured = readBorders(reading, moved);
  const centering = measured.complete ? centeringFrom(measured.widths, measured.errors) : null;
  const problems = reading.quality.filter((finding) => finding.level !== "good");
  const uncertain = reading.outlineConfidence !== null && reading.outlineConfidence < 0.7;

  return (
    <div className="grid gap-6">
      {(problems.length > 0 || uncertain) && (
        <div className="rounded-md border border-control bg-raised p-4">
          <p className="flex items-center gap-2 font-semibold">
            <TriangleAlert size={18} className="shrink-0" aria-hidden="true" />
            {t(problems.some((p) => p.level === "bad") ? "photoBad" : "photoWarn")}
          </p>
          <ul className="mt-2 grid list-disc gap-1 ps-6 text-sm">
            {problems.map(
              ({ check, advice }) => advice && <li key={check}>{t(`advice.${advice}`)}</li>,
            )}
            {uncertain && <li>{t("checkOutline")}</li>}
          </ul>
        </div>
      )}

      <div>
        <BorderEditor
          reading={reading}
          borders={measured.widths}
          known={measured.known}
          onMove={onMoveBorder}
        />
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={onRetake}>
            <RotateCcw size={16} aria-hidden="true" />
            {t("retake")}
          </Button>
          <Button variant="secondary" onClick={onEditOutline}>
            <ScanLine size={16} aria-hidden="true" />
            {t("fixOutline")}
          </Button>
        </div>
      </div>

      <Section title={t("centering")}>
        {centering ? (
          <CenteringTable side={side} centering={centering} widths={measured.widths} />
        ) : (
          <p className="text-muted">{t("noBorder")}</p>
        )}
      </Section>

      <Section title={t("closeUps")}>
        <CloseUps reading={reading} />
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="label-type mb-3 text-lg">{title}</h3>
      {children}
    </section>
  );
}

function readBorders(reading: Reading, moved: Partial<Borders>) {
  const pick = <T,>(value: (side: Side) => T) =>
    ({
      top: value("top"),
      right: value("right"),
      bottom: value("bottom"),
      left: value("left"),
    }) satisfies Record<Side, T>;
  const known = pick((side) => moved[side] !== undefined || reading.borders[side].found);
  return {
    known,
    complete: sides.every((side) => known[side]),
    widths: pick((side) => {
      const found = reading.borders[side];
      return moved[side] ?? (found.found ? found.widthMm : UNKNOWN_BORDER_MM);
    }),
    errors: pick((side) => {
      const found = reading.borders[side];
      return moved[side] === undefined && found.found ? found.errorMm : HAND_ERROR_MM;
    }),
  };
}

function CenteringTable({
  side,
  centering,
  widths,
}: {
  side: CardSide;
  centering: Centering;
  widths: Borders;
}) {
  const t = useTranslations("scan");
  return (
    <>
      <dl className="grid gap-3 sm:grid-cols-2">
        <Axis
          title={t("leftRight")}
          axis={centering.horizontal}
          sides={["left", "right"]}
          widths={widths}
        />
        <Axis
          title={t("topBottom")}
          axis={centering.vertical}
          sides={["top", "bottom"]}
          widths={widths}
        />
      </dl>
      <ul className="mt-4 grid gap-2 text-sm">
        {centeringStandards.map((standard) => {
          const limit = standard[side];
          const verdict = compareWithLimit(centering, limit);
          return (
            <li key={standard.key} className="flex flex-wrap items-baseline gap-x-2">
              <span
                className={cn(
                  "inline-flex items-center gap-1 font-semibold",
                  verdict === "within" && "text-good",
                  verdict === "outside" && "text-danger",
                )}
              >
                {verdict === "within" && <Check size={15} aria-hidden="true" />}
                {t(`verdict.${verdict}`)}
              </span>
              <a href={standard.source} target="_blank" rel="noreferrer" className="underline">
                {t("limit", { company: standard.label, limit: `${limit}/${100 - limit}` })}
              </a>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-sm text-muted">{t("centeringOnly")}</p>
    </>
  );
}

function Axis({
  title,
  axis,
  sides: [first, second],
  widths,
}: {
  title: string;
  axis: AxisCentering;
  sides: [Side, Side];
  widths: Borders;
}) {
  const t = useTranslations("scan");
  const format = useFormatter();
  const share = Math.round(axis.share);
  const millimetres = (side: Side) =>
    t("sideWidth", {
      side: t(`sides.${side}`),
      value: format.number(widths[side], { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
    });
  return (
    <div className="rounded-md bg-raised p-4">
      <dt className="text-sm text-muted">{title}</dt>
      <dd>
        <span className="label-type text-2xl" dir="ltr">
          {share}/{100 - share}
        </span>{" "}
        <span className="text-sm text-muted" dir="ltr">
          ±{format.number(axis.margin, { maximumFractionDigits: 1 })}
        </span>
        <span className="mt-1 block text-sm">
          {millimetres(first)} · {millimetres(second)}
        </span>
      </dd>
    </div>
  );
}

const CORNER_MM = 8;

function CloseUps({ reading }: { reading: Reading }) {
  const t = useTranslations("scan");
  const { card } = reading;
  const px = card.width / cardFormats[reading.format].widthMm;
  const size = CORNER_MM * px;
  const corners = [
    ["topLeft", 0, 0],
    ["topRight", card.width - size, 0],
    ["bottomLeft", 0, card.height - size],
    ["bottomRight", card.width - size, card.height - size],
  ] as const;
  const marks = sides.flatMap((side) => {
    const found = reading.wear[side];
    return found.checked ? found.marks : [];
  });
  const unchecked = sides.filter((side) => !reading.wear[side].checked);
  const allChecked = unchecked.length === 0;

  return (
    <div className="grid gap-4">
      <div className="grid max-w-md grid-cols-2 gap-2" dir="ltr">
        {corners.map(([key, x, y]) => (
          <RasterCanvas
            key={key}
            pixels={card}
            area={{ x, y, width: size, height: size }}
            label={t(`corners.${key}`)}
            className="w-full rounded-md"
          />
        ))}
      </div>
      {marks.length > 0 && (
        <div>
          <p className="mb-2 font-semibold">{t("marksFound", { count: marks.length })}</p>
          <ul className="flex flex-wrap gap-2">
            {marks.slice(0, 12).map((mark) => {
              const view = 5 * px;
              const x = clamp(mark.x + mark.width / 2 - view / 2, 0, card.width - view);
              const y = clamp(mark.y + mark.height / 2 - view / 2, 0, card.height - view);
              return (
                <li key={`${mark.side}-${mark.x}-${mark.y}`}>
                  <RasterCanvas
                    pixels={card}
                    area={{ x, y, width: view, height: view }}
                    label={t("markOn", { side: t(`sides.${mark.side}`) })}
                    className="size-24 rounded-md"
                  />
                  <span className="text-xs text-muted">{t(`sides.${mark.side}`)}</span>
                </li>
              );
            })}
          </ul>
          <p className="mt-2 text-sm text-muted">{t("marksMeaning")}</p>
        </div>
      )}
      {marks.length === 0 && allChecked && <p className="text-sm">{t("noMarks")}</p>}
      {!allChecked && (
        <p className="text-sm text-muted">
          {t("edgesNotChecked", { sides: unchecked.map((side) => t(`sides.${side}`)).join(", ") })}
        </p>
      )}
    </div>
  );
}

const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);
