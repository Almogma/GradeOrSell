"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Panel } from "@/components/ui/panel";
import { Segmented } from "@/components/ui/segmented";
import { useMoney } from "@/features/cards/describe";
import type { Portfolio } from "@/lib/api/client";

const all = ["by_set", "by_rarity", "by_game", "by_kind"] as const;
type Dimension = (typeof all)[number];

/** Where the estimated value is. One bar for each part, from the same start. */
export function Composition({
  portfolio,
  dimensions = all,
  className,
}: {
  portfolio: Portfolio;
  dimensions?: readonly [Dimension, ...Dimension[]];
  className?: string;
}) {
  const t = useTranslations("portfolio");
  const format = useFormatter();
  const money = useMoney();
  const [dimension, setDimension] = useState<Dimension>(dimensions[0]);
  const parts = portfolio[dimension].filter(({ amount }) => Number(amount) > 0);
  const largest = Math.max(...parts.map(({ amount }) => Number(amount)));
  const total = parts.reduce((sum, { amount }) => sum + Number(amount), 0);
  if (Number(portfolio.estimate_total) === 0) return null;

  const nameOf = ({ key, name }: (typeof parts)[number]) => {
    if (key === null) return t("others");
    if (dimension === "by_kind") return t(key === "sealed" ? "kindSealed" : "kindRaw");
    return name || t("noRarity");
  };
  return (
    <Panel
      title={t("composition")}
      note={t("compositionNote")}
      {...(className && { className })}
      actions={
        <Segmented
          label={t("divideBy")}
          value={dimension}
          onChange={setDimension}
          options={dimensions.map((name) => ({ value: name, label: t(name) }))}
        />
      }
    >
      {/* A hidden caption would take the place of the first row, which sets the widths. */}
      <table aria-label={t("composition")} className="w-full table-fixed text-sm">
        <tbody>
          {parts.map((part) => {
            const amount = Number(part.amount);
            return (
              <tr key={part.key ?? "others"}>
                <th scope="row" className="w-1/2 py-1 pe-3 text-start font-normal sm:w-1/3">
                  <bdi className="line-clamp-1 wrap-anywhere" title={nameOf(part)}>
                    {nameOf(part)}
                  </bdi>
                </th>
                <td className="py-1 max-sm:hidden" aria-hidden="true">
                  <span className="block h-3 rounded-e-sm bg-raised">
                    <span
                      className="block h-full min-w-0.5 rounded-e-sm bg-grade-ten"
                      style={{ width: `${(amount / largest) * 100}%` }}
                    />
                  </span>
                </td>
                <td className="w-28 py-1 ps-3 text-end text-muted max-sm:hidden">
                  {t("copies", { count: part.priced })}
                </td>
                <td className="w-28 py-1 ps-3 text-end font-medium">
                  <bdi>{money(part.amount, portfolio.currency)}</bdi>
                </td>
                <td className="w-12 py-1 ps-2 text-end text-muted">
                  <bdi>{format.number(amount / total, { style: "percent" })}</bdi>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Panel>
  );
}
