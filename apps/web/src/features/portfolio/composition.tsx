"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { SelectField } from "@/components/ui/field";
import { useMoney } from "@/features/cards/describe";
import type { Portfolio } from "@/lib/api/client";

const all = ["by_kind", "by_game", "by_set", "by_rarity"] as const;
type Dimension = (typeof all)[number];

/** Where the estimated value is. One bar for each part, from the same start. */
export function Composition({
  portfolio,
  dimensions = all,
}: {
  portfolio: Portfolio;
  dimensions?: readonly [Dimension, ...Dimension[]];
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
    <section
      aria-labelledby="composition-title"
      className="mb-8 rounded-xl border border-line bg-surface p-5"
    >
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <h2 id="composition-title" className="label-type text-xl">
          {t("composition")}
        </h2>
        <SelectField
          label={t("divideBy")}
          value={dimension}
          onChange={(event) => setDimension(event.target.value as Dimension)}
        >
          {dimensions.map((name) => (
            <option key={name} value={name}>
              {t(name)}
            </option>
          ))}
        </SelectField>
      </div>
      <ul className="grid gap-4">
        {parts.map((part) => {
          const amount = Number(part.amount);
          return (
            <li key={part.key ?? "others"}>
              <span className="flex flex-wrap justify-between gap-x-4 text-sm">
                <span className="min-w-0 break-words">
                  <bdi className="font-semibold">{nameOf(part)}</bdi>{" "}
                  <span className="text-muted">{t("copies", { count: part.priced })}</span>
                </span>
                <span>
                  <bdi className="font-semibold">{money(part.amount, portfolio.currency)}</bdi>{" "}
                  <bdi className="text-muted">
                    {format.number(amount / total, { style: "percent" })}
                  </bdi>
                </span>
              </span>
              <span aria-hidden="true" className="mt-1.5 block">
                <span
                  className="block h-2 min-w-0.5 rounded-e-sm bg-control"
                  style={{ width: `${(amount / largest) * 100}%` }}
                />
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-4 text-sm text-muted">{t("compositionNote")}</p>
    </section>
  );
}
