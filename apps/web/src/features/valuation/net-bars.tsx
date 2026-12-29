"use client";

import { useTranslations } from "next-intl";
import { cn } from "@/lib/cn";
import type { Option } from "./rules";

const fills = { raw: "bg-grade-raw", nine: "bg-grade-nine", ten: "bg-grade-ten" };

/**
 * What a buyer pays against what is left, for each way to sell. All bars start at zero and
 * share one scale. The line is what selling raw leaves: a grade has to end behind it to pay.
 */
export function NetBars({
  options,
  money,
}: {
  options: Option[];
  money: (amount: number) => string;
}) {
  const t = useTranslations("valuation");
  const longest = Math.max(...options.flatMap(({ gross, net }) => [gross ?? 0, net ?? 0]), 0);
  if (longest === 0) return null;
  const share = (amount: number) => `${(Math.max(0, amount) / longest) * 100}%`;
  const rawNet = options[0]?.net ?? null;
  return (
    <figure className="min-w-0">
      <figcaption className="text-sm font-medium">{t("barsTitle")}</figcaption>
      <ul className="mt-3 grid gap-3">
        {options.map(({ name, tone, gross, net, isDoubtful }) => (
          <li key={name}>
            <span className="flex items-baseline justify-between gap-3 text-xs">
              <bdi className="font-medium">{name}</bdi>
              <span className="text-muted">
                {gross === null ? (
                  t("noPrice")
                ) : isDoubtful ? (
                  t("doubtful")
                ) : net === null ? (
                  t("noCosts")
                ) : (
                  <>
                    {t.rich("keeps", {
                      net: () => (
                        <bdi
                          className={cn(
                            "text-sm font-semibold",
                            net < 0 ? "text-danger" : "text-ink",
                          )}
                        >
                          {money(net)}
                        </bdi>
                      ),
                      gross: () => <bdi>{money(gross)}</bdi>,
                    })}
                  </>
                )}
              </span>
            </span>
            <span aria-hidden="true" className="relative mt-1 block h-3.5" dir="ltr">
              {gross !== null && (
                <span
                  className={cn(
                    "absolute inset-y-0 left-0 rounded-r-sm border border-control/70",
                    isDoubtful && "border-dashed",
                  )}
                  style={{ width: share(gross) }}
                />
              )}
              {net !== null && net > 0 && (
                <span
                  className={cn("absolute inset-y-0 left-0 rounded-r-sm", fills[tone])}
                  style={{ width: share(net) }}
                />
              )}
              {rawNet !== null && rawNet > 0 && (
                <span
                  className="absolute -inset-y-1 w-0 border-l-2 border-dashed border-ink"
                  style={{ left: share(rawNet) }}
                />
              )}
            </span>
          </li>
        ))}
      </ul>
      <p
        aria-hidden="true"
        className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted"
      >
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-muted" />
          {t("legendNet")}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm border border-control" />
          {t("legendGross")}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-3 border-l-2 border-dashed border-ink" />
          {t("legendRaw")}
        </span>
      </p>
    </figure>
  );
}
