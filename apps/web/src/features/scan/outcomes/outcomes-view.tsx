"use client";

import { useQuery } from "@tanstack/react-query";
import { ScanLine } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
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
      <PageHeader
        crumbs={[{ href: "/scan", label: t("back") }]}
        title={t("title")}
        intro={t("intro")}
      />
      {found.isPending && <Skeleton className="h-60" />}
      <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />
      {found.data?.length === 0 && (
        <Empty icon={ScanLine} title={t("empty")}>
          {t("emptyHelp")}
        </Empty>
      )}
      {found.data && found.data.length > 0 && (
        <>
          <Summary counts={summarize(found.data.map(checkCentering))} />
          <ul className="mt-4 grid gap-4 lg:grid-cols-2">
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
    <Panel title={t("summary")} note={t("meaning")}>
      <dl className="grid grid-cols-3 gap-2">
        {(["agrees", "contradicts", "undecided"] as const).map((name) => (
          <div key={name} className="rounded-lg bg-raised px-3 py-2.5">
            <dt className="caption">{t(`counts.${name}`)}</dt>
            <dd className="text-2xl font-semibold">{counts[name]}</dd>
          </div>
        ))}
      </dl>
      {counts.agrees + counts.contradicts < ENOUGH_CHECKED && (
        <p className="mt-3 text-sm font-medium">{t("tooFew", { count: ENOUGH_CHECKED })}</p>
      )}
    </Panel>
  );
}

function OutcomeItem({ outcome }: { outcome: AssessmentOutcome }) {
  const t = useTranslations("scan");
  const copyState = useCopyState();
  const { card, assessment } = outcome;
  return (
    <li className="panel p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <Link href={`/cards/${card.id}`} className="min-w-0 hover:underline">
          <CardLine card={card} />
        </Link>
        <span className="font-semibold text-lg">
          <bdi>{copyState(card)}</bdi>
        </span>
      </div>
      <p className="mt-3 text-sm font-medium">{t(`outcomes.checks.${checkCentering(outcome)}`)}</p>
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
                        <span dir="ltr" className="font-medium">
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
