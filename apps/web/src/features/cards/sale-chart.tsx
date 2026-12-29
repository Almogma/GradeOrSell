"use client";

import { useTranslations } from "next-intl";
import { useId, useState } from "react";
import { TimeChart } from "@/components/chart/time-chart";
import type { Sales, SaleSummary } from "@/lib/api/client";
import { useMoney } from "./describe";
import { bucketKey, chartGroups } from "./sale-points";

/** Each recorded sale as a dot. No line joins them, because nothing is known in between. */
export function SaleChart({
  sales,
  name,
  withoutTopGrades,
}: {
  sales: Sales;
  name: (summary: SaleSummary) => string;
  /** The chart of the market has these already. */
  withoutTopGrades: boolean;
}) {
  const t = useTranslations("sales");
  const money = useMoney();
  const id = useId();
  const [now] = useState(() => Date.now());
  const [chosen, setChosen] = useState<string>();
  const groups = chartGroups(sales).filter(
    ({ summary }) =>
      !withoutTopGrades ||
      summary.grading_company !== "PSA" ||
      !["9", "10"].includes(summary.grade ?? ""),
  );
  const shown = groups.find(({ summary }) => bucketKey(summary) === chosen) ?? groups[0];
  if (!shown) return null;
  const { summary, points } = shown;
  const text = (amount: number) => money(String(amount), summary.currency) ?? "";
  const amounts = points.map(({ amount }) => amount);
  return (
    <div className="border-t border-line py-3">
      <div className="mb-1 flex min-h-8 flex-wrap items-center gap-2 text-sm">
        <label htmlFor={id} className="text-muted">
          {t("chartOf")}
        </label>
        {groups.length > 1 ? (
          <select
            id={id}
            value={bucketKey(summary)}
            onChange={(event) => setChosen(event.target.value)}
            className="min-h-8 select-arrow rounded-md border border-control/70 bg-surface ps-2.5 text-sm pointer-coarse:min-h-control"
          >
            {groups.map((group) => (
              <option key={bucketKey(group.summary)} value={bucketKey(group.summary)}>
                {name(group.summary)} · {group.summary.currency}
              </option>
            ))}
          </select>
        ) : (
          <bdi className="font-medium">{name(summary)}</bdi>
        )}
      </div>
      <TimeChart
        key={bucketKey(summary)}
        series={[{ name: name(summary), tone: "value", look: "dots", parts: [points] }]}
        start={points[0]?.at ?? now}
        end={now}
        className="h-44"
        text={text}
        label={t("chartLabel", {
          name: name(summary),
          count: points.length,
          low: text(Math.min(...amounts)),
          high: text(Math.max(...amounts)),
        })}
        levels={summary.value ? [{ amount: Number(summary.value), label: t("median") }] : []}
      />
    </div>
  );
}
