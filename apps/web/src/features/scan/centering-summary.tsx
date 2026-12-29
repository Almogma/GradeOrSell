"use client";

import { useFormatter, useTranslations } from "next-intl";
import type { AxisCentering, Borders, Centering, Side } from "./vision/centering";

export function CenteringSummary({ centering, widths }: { centering: Centering; widths: Borders }) {
  const t = useTranslations("scan");
  return (
    <dl className="grid gap-2 sm:grid-cols-2">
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
    <div className="rounded-lg bg-raised px-3 py-2.5">
      <dt className="caption">{title}</dt>
      <dd>
        <span className="font-semibold text-lg" dir="ltr">
          {share}/{100 - share}
        </span>{" "}
        <span className="text-sm text-muted" dir="ltr">
          ±{format.number(axis.margin, { maximumFractionDigits: 1 })}
        </span>
        <span className="block text-xs text-muted">
          {millimetres(first)} · {millimetres(second)}
        </span>
      </dd>
    </div>
  );
}
