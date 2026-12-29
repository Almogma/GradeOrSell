"use client";

import { useFormatter, useTranslations } from "next-intl";

/** How many copies the company graded. What is not known says so, because it is not zero. */
export function Population({
  count,
  of,
  isShort = false,
}: {
  count: number | null | undefined;
  of: "grade" | "total";
  isShort?: boolean;
}) {
  const t = useTranslations("gradedPrices");
  const format = useFormatter();
  if (count === null || count === undefined) {
    if (!isShort) return <span>{t("populationUnknown")}</span>;
    return (
      <span title={t("populationUnknown")}>
        <span className="sr-only">{t("populationUnknown")}</span>
        <bdi aria-hidden="true">POP –</bdi>
      </span>
    );
  }
  return (
    <span title={of === "grade" ? t("populationHint") : undefined}>
      {t.rich(of === "grade" ? "population" : "populationTotal", {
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
