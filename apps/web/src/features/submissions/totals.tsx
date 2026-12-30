"use client";

import { useTranslations } from "next-intl";
import { Delta } from "@/components/ui/delta";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useMoney } from "@/features/cards/describe";
import type { Submission } from "@/lib/api/client";

/** What it costs, what was expected and what it brought. Each says how many cards it covers. */
export function Totals({
  submission: { totals, currency, status, is_imported },
}: {
  submission: Submission;
}) {
  const t = useTranslations("submissions");
  const money = useMoney();
  const isPlanning = status === "under_review" || status === "ready";
  const unknown = <span className="text-lg font-medium text-muted">{t("unknown")}</span>;
  const covers = (count: number) =>
    count > 0 && count < totals.cards && t("covers", { count, total: totals.cards });
  const gain = (amount: string | null | undefined) =>
    amount ? <Delta amount={Number(amount)} currency={currency} /> : unknown;
  return (
    <StatStrip className={is_imported ? "grid-cols-2" : "grid-cols-2 lg:grid-cols-4"}>
      <Stat
        label={t("cost")}
        value={totals.cost ? <bdi>{money(totals.cost, currency)}</bdi> : unknown}
        note={covers(totals.cost_of)}
      />
      {/* What was expected of results of the past is not known, and never will be. */}
      {!is_imported && (
        <>
          <Stat
            label={t("expected")}
            value={gain(totals.expected_gain)}
            note={covers(totals.expected_of) || t(isPlanning ? "expectedLive" : "expectedFrozen")}
          />
          <Stat
            label={t("actual")}
            value={gain(totals.actual_gain)}
            note={covers(totals.actual_of) || t("actualNote")}
          />
        </>
      )}
      <Stat
        label={t("tens")}
        value={
          totals.graded > 0 ? t("share", { tens: totals.tens, graded: totals.graded }) : unknown
        }
      />
    </StatStrip>
  );
}
