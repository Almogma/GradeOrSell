"use client";

import { Check, RotateCcw, ScanLine, TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import { combineBorders } from "./borders";
import { BorderEditor } from "./border-editor";
import { CenteringSummary } from "./centering-summary";
import { RasterCanvas } from "./raster-canvas";
import type { Reading } from "./use-scan";
import { cardFormats } from "./vision/card-format";
import { centeringFrom, sides, type Borders, type Centering, type Side } from "./vision/centering";
import { centeringStandards, compareWithLimit, type CardSide } from "./vision/standards";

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
  const measured = combineBorders(reading, moved);
  const centering = measured.complete ? centeringFrom(measured.widths, measured.errors) : null;
  const problems = reading.quality.filter((finding) => finding.level !== "good");
  const uncertain = reading.outlineConfidence !== null && reading.outlineConfidence < 0.7;

  return (
    <div className="grid gap-5">
      {(problems.length > 0 || uncertain) && (
        <div className="rounded-lg bg-warn-soft p-3">
          <p className="flex items-center gap-2 text-sm font-medium">
            <TriangleAlert size={16} className="shrink-0 text-warn" aria-hidden="true" />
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
          <p className="text-sm text-muted">{t("noBorder")}</p>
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
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      {children}
    </section>
  );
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
      <CenteringSummary centering={centering} widths={widths} />
      <ul className="mt-4 grid gap-2 text-sm">
        {centeringStandards.map((standard) => {
          const limit = standard[side];
          const verdict = compareWithLimit(centering, limit);
          return (
            <li key={standard.key} className="flex flex-wrap items-baseline gap-x-2">
              <span
                className={cn(
                  "inline-flex items-center gap-1 font-medium",
                  verdict === "within" && "text-good",
                  verdict === "outside" && "text-danger",
                )}
              >
                {verdict === "within" && <Check size={15} aria-hidden="true" />}
                {t(`verdict.${verdict}`)}
              </span>
              <a
                href={standard.source}
                target="_blank"
                rel="noreferrer"
                className="hover:underline"
              >
                {t("limit", { company: standard.label, limit: `${limit}/${100 - limit}` })}
              </a>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-xs text-muted">{t("centeringOnly")}</p>
    </>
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
          <p className="mb-2 text-sm font-medium">{t("marksFound", { count: marks.length })}</p>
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
          <p className="mt-2 text-xs text-muted">{t("marksMeaning")}</p>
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
