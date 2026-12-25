"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { CardLine } from "@/features/cards/card-line";
import { useCopyState } from "@/features/cards/describe";
import type { AssessmentOutcome } from "@/lib/api/client";
import { gradedAssessments } from "../queries";
import { SeenOnCard } from "../seen-on-card";
import { centeringFrom } from "../vision/centering";
import { checkCentering, ENOUGH_CHECKED, summarize, type OutcomeSummary } from "./outcomes";

/** What was found in a scan, next to the grade the card received afterwards. */
export function OutcomesView() {
  const t = useTranslations("scan.outcomes");
  const found = useQuery(gradedAssessments);
  return (
    <>
      <Link href="/scan" className="text-sm font-semibold text-action hover:underline">
        {t("back")}
      </Link>
      <h1 className="label-type mt-2 text-3xl">{t("title")}</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">{t("intro")}</p>
      {found.isPending && <Skeleton className="h-60" />}
      <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />
      {found.data?.length === 0 && (
        <div className="max-w-prose rounded-xl border border-line bg-surface p-5">
          <h2 className="font-semibold">{t("empty")}</h2>
          <p className="mt-1 text-muted">{t("emptyHelp")}</p>
        </div>
      )}
      {found.data && found.data.length > 0 && (
        <>
          <Summary counts={summarize(found.data.map(checkCentering))} />
          <ul className="mt-6 grid gap-4 lg:grid-cols-2">
            {found.data.map((outcome) => (
              <OutcomeItem key={outcome.assessment.id} outcome={outcome} />
            ))}
          </ul>
        </>
      )}
    </>
  );
}

function Summary({ counts }: { counts: OutcomeSummary }) {
  const t = useTranslations("scan.outcomes");
  return (
    <section
      aria-labelledby="summary-title"
      className="rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="summary-title" className="label-type text-xl">
        {t("summary")}
      </h2>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {(["agrees", "contradicts", "undecided"] as const).map((name) => (
          <div key={name} className="rounded-md bg-raised p-4">
            <dt className="text-sm text-muted">{t(`counts.${name}`)}</dt>
            <dd className="label-type text-2xl">{counts[name]}</dd>
          </div>
        ))}
      </dl>
      {counts.agrees + counts.contradicts < ENOUGH_CHECKED && (
        <p className="mt-4 text-sm font-semibold">{t("tooFew", { count: ENOUGH_CHECKED })}</p>
      )}
      <p className="mt-2 max-w-prose text-sm text-muted">{t("meaning")}</p>
    </section>
  );
}

function OutcomeItem({ outcome }: { outcome: AssessmentOutcome }) {
  const t = useTranslations("scan");
  const copyState = useCopyState();
  const { card, assessment } = outcome;
  return (
    <li className="rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <Link href={`/cards/${card.id}`} className="min-w-0 hover:underline">
          <CardLine card={card} />
        </Link>
        <span className="label-type text-xl">
          <bdi>{copyState(card)}</bdi>
        </span>
      </div>
      <p className="mt-3 text-sm font-semibold">
        {t(`outcomes.checks.${checkCentering(outcome)}`)}
      </p>
      <dl className="mt-2 grid gap-1 text-sm">
        {assessment.sides.map(({ side, borders, evidence }) => {
          const centering =
            borders && evidence.border_errors && centeringFrom(borders, evidence.border_errors);
          return (
            <div key={side} className="flex flex-wrap gap-x-1.5">
              <dt className="text-muted">{t(side)}:</dt>
              <dd>
                {centering
                  ? (["horizontal", "vertical"] as const).map((axis, index) => (
                      <span key={axis}>
                        {index > 0 && " · "}
                        {t(axis === "horizontal" ? "leftRight" : "topBottom")}{" "}
                        <span dir="ltr" className="font-semibold">
                          {Math.round(centering[axis].share)}/
                          {100 - Math.round(centering[axis].share)}
                        </span>
                      </span>
                    ))
                  : t("centeringNotMeasured")}
              </dd>
            </div>
          );
        })}
      </dl>
      <SeenOnCard assessment={assessment} />
    </li>
  );
}
