"use client";

import { useFormatter, useTranslations } from "next-intl";

/** How many copies the company graded. What is not known says so, because it is not zero. */
export function Population({
  count,
  of,
  isPlain = false,
}: {
  count: number | null | undefined;
  of: "grade" | "total";
  /** Without words, where a heading says what it is of. */
  isPlain?: boolean;
}) {
  const t = useTranslations("gradedPrices");
  const format = useFormatter();
  if (count === null || count === undefined) return <span>{t("populationUnknown")}</span>;
  return (
    <span title={t(of === "grade" ? "populationHint" : "populationHintTotal")}>
      {t.rich(of === "grade" || isPlain ? "population" : "populationTotal", {
        // The word and its number read from the left, also in a Hebrew line.
        count: () => (
          <bdi dir="ltr" className="whitespace-nowrap">
            POP {format.number(count)}
          </bdi>
        ),
      })}
    </span>
  );
}
