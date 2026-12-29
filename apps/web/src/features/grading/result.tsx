"use client";

import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import type { GradingAssessment, Scenario } from "@/lib/api/client";
import { OddsChart } from "./odds-chart";

/** Money with its sign, because here every amount is a gain or a loss. */
export function useSignedMoney(currency: string) {
  const format = useFormatter();
  return (amount: string | null | undefined) =>
    amount === null || amount === undefined
      ? undefined
      : format.number(Number(amount), { style: "currency", currency, signDisplay: "exceptZero" });
}

export function GradingResult({
  assessment: { result, scenario, sensitivity, raw_value },
  currency,
  company,
}: {
  assessment: GradingAssessment;
  currency: string;
  company: string;
}) {
  const t = useTranslations("grading");
  const format = useFormatter();
  const signed = useSignedMoney(currency);
  const money = (amount: string) => format.number(Number(amount), { style: "currency", currency });
  const percent = (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 1 });

  if (!result) return <Notice>{t("needFee")}</Notice>;
  if (result.is_raw_value_missing) return <Notice>{t("needRaw")}</Notice>;
  if (result.missing.length > 0) {
    const grades = result.missing.map((grade) => `${company} ${grade ?? ""}`).join(", ");
    return <Notice>{t("needValues", { grades })}</Notice>;
  }
  const expected = result.expectation;
  if (!expected || raw_value === null) return <Notice>{t("needOdds")}</Notice>;

  const isBetter = Number(expected.versus_raw) > 0;
  return (
    <div className="mt-6 border-t border-line pt-5" aria-live="polite">
      <p className="text-sm text-muted">{t(isBetter ? "gradingBetter" : "rawBetter")}</p>
      <p className="mt-1 text-3xl font-semibold">
        <bdi>{signed(expected.versus_raw)}</bdi>
      </p>
      <p className="mt-1 text-sm">
        {t("chanceOfLoss", { chance: percent(expected.chance_of_loss) })}{" "}
        {expected.break_even === "probability"
          ? t("breakEven", { chance: percent(expected.break_even_probability ?? "0") })
          : t(`breakEven_${expected.break_even}`)}
      </p>

      <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 text-sm sm:grid-cols-3">
        <Figure name={t("rawNet")} value={money(result.raw.proceeds ?? "0")} />
        <Figure name={t("gradedNet")} value={money(expected.proceeds)} />
        <Figure name={t("riskAdjusted")} value={money(expected.risk_adjusted)} />
        <Figure name={t("worst")} value={money(expected.worst)} />
        <Figure name={t("best")} value={money(expected.best)} />
        <Figure name={t("maxCost")} value={money(expected.break_even_grading_cost)} />
        {expected.return_on_grading && (
          <Figure name={t("return")} value={percent(expected.return_on_grading)} />
        )}
        {result.raw.total_profit && (
          <Figure name={t("rawProfit")} value={signed(result.raw.total_profit) ?? ""} />
        )}
      </dl>

      {expected.versus_raw_without_top_grade && (
        <OddsChart
          without={Number(expected.versus_raw_without_top_grade)}
          withTop={Number(expected.versus_raw_with_top_grade)}
          assumed={Number(topOutcome(scenario)?.probability ?? 0) * 100}
          currency={currency}
        />
      )}

      {sensitivity.length > 0 && (
        <table className="mt-6 w-full text-sm">
          <caption className="mb-2 text-start font-semibold">{t("sensitivity")}</caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className="pb-1 text-start text-xs font-medium">
                {t("ifThisChanges")}
              </th>
              <th scope="col" className="pb-1 text-end text-xs font-medium">
                <bdi>−20%</bdi>
              </th>
              <th scope="col" className="pb-1 text-end text-xs font-medium">
                <bdi>+20%</bdi>
              </th>
            </tr>
          </thead>
          <tbody>
            {sensitivity.map(({ factor, lower, higher }) => (
              <tr key={factor} className="border-t border-line">
                <th scope="row" className="py-2 text-start font-normal">
                  {t(`factor_${factor}`)}
                </th>
                <td className="py-2 text-end">
                  <bdi>{signed(lower)}</bdi>
                </td>
                <td className="py-2 text-end">
                  <bdi>{signed(higher)}</bdi>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function topOutcome({ outcomes }: Scenario) {
  return outcomes.toSorted((one, other) => Number(other.grade) - Number(one.grade))[0];
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="mt-6 border-t border-line pt-5 text-sm text-muted">
      {children}
    </p>
  );
}

function Figure({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt className="text-muted">{name}</dt>
      <dd className="mt-0.5 font-semibold">
        <bdi>{value}</bdi>
      </dd>
    </div>
  );
}
