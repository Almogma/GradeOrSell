"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ScanLine } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type Assessment } from "@/lib/api/client";
import { CenteringSummary } from "./centering-summary";
import { assessmentsKey, cardAssessments } from "./queries";
import { centeringFrom } from "./vision/centering";

/** Photos and findings of one physical card, newest first. */
export function CardAssessments({ cardId, canAdd }: { cardId: string; canAdd: boolean }) {
  const t = useTranslations("scan");
  const client = useQueryClient();
  const [removing, setRemoving] = useState<string | null>(null);
  const found = useQuery(cardAssessments(cardId));
  const remove = useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.DELETE("/api/v1/assessments/{assessment_id}", {
          params: { path: { assessment_id: id } },
        }),
      ),
    onSuccess: async () => {
      setRemoving(null);
      await client.invalidateQueries({ queryKey: assessmentsKey(cardId) });
    },
  });
  if (!canAdd && found.data?.length === 0) return null;

  return (
    <section className="mt-10 max-w-3xl" aria-labelledby="assessments-title">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 id="assessments-title" className="label-type text-xl">
          {t("history")}
        </h2>
        {canAdd && (
          <ButtonLink href={`/scan?card=${cardId}`} variant="secondary">
            <ScanLine size={18} aria-hidden="true" />
            {t("scanThis")}
          </ButtonLink>
        )}
      </div>
      {found.isPending && <Skeleton className="h-40" />}
      <ErrorNotice error={found.error} />
      {found.data?.length === 0 && <p className="text-muted">{t("noHistory")}</p>}
      <ul className="grid gap-4">
        {found.data?.map((assessment) => (
          <AssessmentItem
            key={assessment.id}
            assessment={assessment}
            onRemove={() => setRemoving(assessment.id)}
          />
        ))}
      </ul>
      <Confirm
        open={removing !== null}
        onClose={() => setRemoving(null)}
        title={t("removeQuestion")}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => removing && remove.mutate(removing)}
        busy={remove.isPending}
        error={remove.error}
      />
    </section>
  );
}

function AssessmentItem({
  assessment,
  onRemove,
}: {
  assessment: Assessment;
  onRemove: () => void;
}) {
  const t = useTranslations("scan");
  const format = useFormatter();
  const seen = (["corners", "edges", "surface"] as const).map((name) => ({
    name,
    value: assessment[name] ?? ("none" as const),
  }));
  return (
    <li className="rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">
          {format.dateTime(new Date(assessment.created_at), {
            dateStyle: "medium",
            timeStyle: "short",
          })}
        </h3>
        <Button variant="quiet" onClick={onRemove}>
          {t("remove")}
        </Button>
      </div>
      <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {seen.map(({ name, value }) => (
          <div key={name} className="flex gap-1.5">
            <dt className="text-muted">{t(`attributes.${name}`)}:</dt>
            <dd className="font-semibold">{t(`observations.${value}`)}</dd>
          </div>
        ))}
      </dl>
      {assessment.notes && (
        <p className="mt-3 break-words whitespace-pre-line">
          <bdi>{assessment.notes}</bdi>
        </p>
      )}
      <div className="mt-4 grid gap-5">
        {assessment.sides.map((side) => {
          const { borders } = side;
          const errors = side.evidence.border_errors;
          return (
            <div key={side.side} className="flex gap-4">
              {side.image_id && (
                <a href={`/api/v1/card-images/${side.image_id}`} target="_blank" rel="noreferrer">
                  {/* The API makes the small copy, and only signed-in browsers may load it. */}
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`/api/v1/card-images/${side.image_id}?small=true`}
                    alt={t(side.side === "front" ? "photoOfFront" : "photoOfBack")}
                    loading="lazy"
                    className="w-24 rounded-md sm:w-32"
                  />
                </a>
              )}
              <div className="min-w-0 flex-1">
                <h4 className="mb-2 font-semibold">{t(side.side)}</h4>
                {borders && errors ? (
                  <CenteringSummary centering={centeringFrom(borders, errors)} widths={borders} />
                ) : (
                  <p className="text-sm text-muted">{t("centeringNotMeasured")}</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </li>
  );
}
