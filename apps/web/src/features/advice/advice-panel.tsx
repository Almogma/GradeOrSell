"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { CardAdvice, PastAdvice } from "@/lib/api/client";
import { useReasons, Verdict } from "./describe";
import { cardAdvice, pastAdvice } from "./queries";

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
      <Earlier cardId={cardId} />
    </section>
  );
}

/** How the advice changed, with what was said at the time. */
function Earlier({ cardId }: { cardId: string }) {
  const t = useTranslations("advice");
  const past = useQuery(pastAdvice(cardId));
  // The first one only says where it started.
  if (!past.data || past.data.length < 2) return null;
  return (
    <details className="mt-2 text-sm">
      <summary className="min-h-11 cursor-pointer content-center font-semibold">
        {t("earlier")}
      </summary>
      <ol className="grid gap-3">
        {past.data.map((item) => (
          <EarlierAdvice key={item.created_at} {...item} />
        ))}
      </ol>
    </details>
  );
}

function EarlierAdvice({ created_at, currency, raw_value, advice }: PastAdvice) {
  const t = useTranslations("advice");
  const format = useFormatter();
  const raw = useMoney()(raw_value, currency);
  const [reason] = useReasons(currency)(advice);
  return (
    <li className="border-t border-line pt-2">
      <span className="flex flex-wrap justify-between gap-x-4">
        <Verdict category={advice.category} />
        <span className="text-muted">
          {raw && (
            <>
              <bdi>{t("raw", { amount: raw })}</bdi> ·{" "}
            </>
          )}
          <bdi>
            <time dateTime={created_at}>
              {format.dateTime(new Date(created_at), { dateStyle: "medium" })}
            </time>
          </bdi>
        </span>
      </span>
      <span className="block text-muted">{reason}</span>
    </li>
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
