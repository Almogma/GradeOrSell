"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { CardAdvice } from "@/lib/api/client";
import { useReasons, Verdict } from "./describe";
import { cardAdvice } from "./queries";

const dimensions = ["profitability", "market", "condition", "data_quality"] as const;

/** What the rules say about one ungraded card, and why. */
export function AdvicePanel({ cardId }: { cardId: string }) {
  const t = useTranslations("advice");
  const advice = useQuery(cardAdvice(cardId));
  return (
    <section
      aria-labelledby="advice-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="advice-title" className="font-semibold">
        {t("panelTitle")}
      </h2>
      {advice.isPending && <Skeleton className="mt-4 h-24" />}
      {advice.isError && <ErrorNotice error={advice.error} />}
      {advice.data && <Explained {...advice.data} />}
    </section>
  );
}

function Explained({ advice, currency }: CardAdvice) {
  const t = useTranslations("advice");
  const reasons = useReasons(currency)(advice);
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const figures = [
    ["needed", money(advice.needed_top_value, currency)],
    ["upside", signed(advice.upside)],
    ["downside", signed(advice.downside)],
    ["gradingCost", money(advice.grading_cost, currency)],
  ] as const;
  const shown = figures.filter(([, value]) => value !== undefined);
  return (
    <>
      <p className="mt-2 text-2xl">
        <Verdict category={advice.category} />
      </p>
      <ul className="mt-2 grid list-disc gap-1 ps-5 text-sm">
        {reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      {shown.length > 0 && (
        <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 text-sm sm:grid-cols-4">
          {shown.map(([name, value]) => (
            <div key={name}>
              <dt className="text-muted">{t(name)}</dt>
              <dd className="font-semibold">
                <bdi>{value}</bdi>
              </dd>
            </div>
          ))}
        </dl>
      )}
      <details className="mt-4 text-sm">
        <summary className="min-h-11 cursor-pointer content-center font-semibold">
          {advice.score === null ? t("scores") : t("scoresWith", { score: advice.score })}
        </summary>
        <dl className="grid max-w-md gap-2">
          {dimensions.map((name) => {
            const value = advice.scores[name];
            return (
              <div key={name} className="flex justify-between gap-4 border-t border-line pt-2">
                <dt>{t(`score_${name}`)}</dt>
                <dd className="font-semibold">
                  {value === null ? (
                    <span className="font-normal text-muted">{t("unknown")}</span>
                  ) : (
                    t("outOf", { value })
                  )}
                </dd>
              </div>
            );
          })}
        </dl>
        <p className="mt-3 text-muted">{t("scoresNote")}</p>
      </details>
      <p className="mt-2 text-sm text-muted">{t("notPrediction")}</p>
    </>
  );
}
