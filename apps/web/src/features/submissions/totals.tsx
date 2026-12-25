"use client";

import { useTranslations } from "next-intl";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { Submission } from "@/lib/api/client";

/** What it costs, what was expected and what it brought. Each says how many cards it covers. */
export function Totals({ submission: { totals, currency } }: { submission: Submission }) {
  const t = useTranslations("submissions");
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const figures = [
    ["cost", money(totals.cost, currency), totals.cost_of],
    ["expected", signed(totals.expected_gain), totals.expected_of],
    ["actual", signed(totals.actual_gain), totals.actual_of],
  ] as const;
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
      {figures.map(([name, value, count]) => (
        <div key={name}>
          <dt className="text-muted">{t(name)}</dt>
          <dd className="font-semibold">{value ? <bdi>{value}</bdi> : t("unknown")}</dd>
          {count > 0 && count < totals.cards && (
            <dd className="text-muted">{t("covers", { count, total: totals.cards })}</dd>
          )}
        </div>
      ))}
      {totals.graded > 0 && (
        <div>
          <dt className="text-muted">{t("tens")}</dt>
          <dd className="font-semibold">
            {t("share", { tens: totals.tens, graded: totals.graded })}
          </dd>
        </div>
      )}
    </dl>
  );
}
