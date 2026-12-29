"use client";

import { useQuery } from "@tanstack/react-query";
import {
  CircleDollarSign,
  CircleHelp,
  CirclePause,
  Sparkles,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { ConfidenceBadge } from "@/components/ui/confidence-badge";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardWorth } from "@/features/graded-sales/queries";
import { cardGrading } from "@/features/grading/queries";
import { useSignedMoney } from "@/features/grading/result";
import type { CardAdvice, GradingAssessment, WorthRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { Earlier } from "./earlier";
import { decide, type Decision } from "./decision";
import { useReasons } from "./describe";
import { cardAdvice } from "./queries";
import { Scores } from "./scores";

const looks: Record<Decision, { icon: LucideIcon; color: string }> = {
  strong: { icon: Sparkles, color: "bg-good-soft text-good" },
  consider: { icon: TrendingUp, color: "bg-action-soft text-action" },
  sell: { icon: CircleDollarSign, color: "bg-warn-soft text-warn" },
  hold: { icon: CirclePause, color: "bg-raised text-ink" },
  insufficient: { icon: CircleHelp, color: "bg-raised text-muted" },
};

const REASONS = 3;

/** What to do with one ungraded card, and on what that rests, to be read in a few seconds. */
export function DecisionPanel({ cardId, className }: { cardId: string; className?: string }) {
  const t = useTranslations("advice");
  const advice = useQuery(cardAdvice(cardId));
  const worth = useQuery(cardWorth(cardId));
  const grading = useQuery(cardGrading(cardId));
  const error = advice.error ?? worth.error ?? grading.error;
  return (
    <section
      aria-labelledby="advice-title"
      className={cn("@container min-w-0 panel p-4", className)}
    >
      <h2 id="advice-title" className="caption">
        {t("panelTitle")}
      </h2>
      <ErrorNotice error={error} />
      {!error && (!advice.data || !worth.data || !grading.data) && (
        <Skeleton className="mt-2 h-64" />
      )}
      {advice.data && worth.data && grading.data && (
        <Explained advice={advice.data} worth={worth.data} grading={grading.data} />
      )}
      <Earlier cardId={cardId} />
    </section>
  );
}

function Explained({
  advice: { advice, currency },
  worth,
  grading,
}: {
  advice: CardAdvice;
  worth: WorthRow;
  grading: GradingAssessment;
}) {
  const t = useTranslations();
  const format = useFormatter();
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const reasons = useReasons(currency)(advice);
  const decision = decide(advice.category, worth.verdict);
  const { icon: Icon, color } = looks[decision];
  const { price, shares, average } = worth;
  const [ten] = price.prices;

  // With the owner's own odds, else with how often PSA gave each grade.
  const benefit = advice.expectation?.versus_raw ?? (shares ? average : null);
  const basis = advice.expectation ? "ownOdds" : "psaOdds";
  const top = ten && `${price.company} ${ten.grade}`;
  const figures: [string, ReactNode, ReactNode?][] = [
    [
      t("advice.gain"),
      benefit === null ? null : (
        <span className={Number(benefit) > 0 ? "text-good" : "text-danger"}>{signed(benefit)}</span>
      ),
      benefit !== null && t(`advice.${basis}`),
    ],
    [
      t("advice.breakEven"),
      money(advice.needed_top_value ?? price.needed, currency),
      top && t("advice.asGrade", { grade: top }),
    ],
    [
      t("advice.gradingCost"),
      money(worth.cost ?? advice.grading_cost, currency),
      t("advice.gradingCostHint"),
    ],
    [
      t("advice.downside"),
      advice.downside === null ? null : (
        <span className={Number(advice.downside) < 0 ? "text-danger" : undefined}>
          {signed(advice.downside)}
        </span>
      ),
      advice.expectation &&
        t("advice.lossChance", {
          chance: format.number(Number(advice.expectation.chance_of_loss), {
            style: "percent",
            maximumFractionDigits: 0,
          }),
        }),
    ],
  ];
  return (
    <>
      <p className={cn("mt-2 flex items-start gap-2.5 rounded-lg px-3 py-2.5", color)}>
        <Icon size={20} aria-hidden="true" className="mt-0.5 shrink-0" />
        <span className="min-w-0">
          <span className="block text-xl font-semibold">{t(`advice.decision_${decision}`)}</span>
          <span className="block text-sm text-ink">
            {/* The list of recommendations calls it by this name. */}
            {(advice.category === "inspect" || advice.category === "conditional_grade") &&
              `${t(`advice.${advice.category}`)}. `}
            {t(`worthGrading.verdict_${worth.verdict}`, { company: price.company })}
          </span>
        </span>
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 @2xl:grid-cols-4">
        {figures.map(([name, value, note]) => (
          <div key={name} className="min-w-0">
            <dt className="caption">{name}</dt>
            <dd className="text-lg font-semibold">
              {value ? <bdi>{value}</bdi> : <Unknown>{t("advice.unknown")}</Unknown>}
            </dd>
            {value && note && <dd className="text-xs text-muted">{note}</dd>}
          </div>
        ))}
      </dl>
      {ten?.confidence && (
        <p className="mt-3 flex items-center justify-between gap-3 border-t border-line pt-2.5 text-sm">
          <span className="text-muted">{t("advice.dataConfidence")}</span>
          <ConfidenceBadge confidence={ten.confidence} />
        </p>
      )}
      <h3 className="mt-3 border-t border-line pt-3 caption">{t("advice.reasons")}</h3>
      <ul className="mt-1.5 grid gap-1.5 text-sm">
        {reasons.slice(0, REASONS).map((reason) => (
          <li key={reason} className="flex gap-2">
            <span aria-hidden="true" className="mt-2 size-1 shrink-0 rounded-full bg-muted" />
            {reason}
          </li>
        ))}
      </ul>
      <div className="mt-2 border-t border-line pt-1">
        <Costs grading={grading} />
        <Scores advice={advice} rest={reasons.slice(REASONS)} />
      </div>
      <p className="mt-1 text-xs text-muted">{t("advice.notPrediction")}</p>
    </>
  );
}

const Unknown = ({ children }: { children: ReactNode }) => (
  <span className="text-sm font-normal text-muted">{children}</span>
);

/** Every cost that the numbers above take off, so that nothing is hidden in a total. */
function Costs({ grading: { scenario, fee } }: { grading: GradingAssessment }) {
  const t = useTranslations("grading");
  const format = useFormatter();
  const money = useMoney();
  const { currency } = scenario;
  const fixed = Number(scenario.selling_fixed ?? 0);
  const rate = Number(scenario.selling_rate ?? 0);
  const lines: [string, string | undefined][] = [
    [
      fee && !scenario.grading_fee ? t("feeAtLevel", { level: fee.level }) : t("grading_fee"),
      money(scenario.grading_fee ?? fee?.amount, currency),
    ],
    [t("sending"), money(scenario.sending, currency)],
    [t("shipping"), money(scenario.shipping, currency)],
    [
      t("other_costs"),
      Number(scenario.other_costs) ? money(scenario.other_costs, currency) : undefined,
    ],
    [
      t("sellingFees"),
      [
        rate > 0 && format.number(rate, { style: "percent", maximumFractionDigits: 2 }),
        fixed > 0 && money(String(fixed), currency),
      ]
        .filter(Boolean)
        .join(" + "),
    ],
  ];
  return (
    <details className="text-sm">
      <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
        {t("costBreakdown")}
      </summary>
      <dl className="grid gap-1 pb-2">
        {lines
          .filter(([, value]) => Boolean(value))
          .map(([name, value]) => (
            <div key={name} className="flex justify-between gap-4">
              <dt className="text-muted">{name}</dt>
              <dd>
                <bdi>{value}</bdi>
              </dd>
            </div>
          ))}
      </dl>
      <a href="#grading-title" className="font-medium text-action hover:underline">
        {t("changeCosts")}
      </a>
    </details>
  );
}
