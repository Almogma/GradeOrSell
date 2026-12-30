"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type CollectedSales } from "@/lib/api/client";
import { describeEntry, EntryChooser } from "./entry-chooser";
import { collectedSales } from "./queries";

/** Where the collected sales of this printing come from, and whether that is the right card. */
export function CollectedPanel({ cardId }: { cardId: string }) {
  const t = useTranslations("gradedSales");
  const found = useQuery(collectedSales(cardId));
  const result = found.data?.result;
  if (!result) return null;
  const needsChoice = result.status === "review";
  return (
    <div className="text-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="font-medium">
            {t.rich("from", { source: () => <bdi>{result.source}</bdi> })}
          </h3>
          <State result={result} />
        </div>
        {!needsChoice && <CheckButton cardId={cardId} />}
      </div>
      {result.entry && (
        <p className="mt-1">
          <a
            href={result.entry.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 font-medium text-action hover:underline"
          >
            <bdi>{describeEntry(result.entry)}</bdi>
            <ExternalLink size={14} className="shrink-0" aria-hidden="true" />
          </a>
        </p>
      )}
      {(result.candidates.length > 0 || result.entry) && (
        <details className="mt-1" open={needsChoice || undefined}>
          <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
            {t(needsChoice ? "choose" : "change")}
          </summary>
          <EntryChooser cardId={cardId} result={result} />
        </details>
      )}
    </div>
  );
}

function State({ result: { status, doubt, entry, checked_at } }: { result: CollectedSales }) {
  const t = useTranslations("gradedSales");
  const format = useFormatter();
  const isWaiting = entry && !checked_at;
  const text = isWaiting
    ? "state_waiting"
    : status === "review" && doubt
      ? "state_doubt"
      : (`state_${status}` as const);
  return (
    <p className="text-xs text-muted">
      {t(text)}
      {checked_at && (
        <>
          {" "}
          {t("checked", { date: format.dateTime(new Date(checked_at), { dateStyle: "medium" }) })}
        </>
      )}
    </p>
  );
}

function CheckButton({ cardId }: { cardId: string }) {
  const t = useTranslations("gradedSales");
  const client = useQueryClient();
  const check = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/cards/{card_id}/graded-sales/check", {
          params: { path: { card_id: cardId } },
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: cardsKey }),
  });
  return (
    <div className="grid gap-2">
      <Button variant="secondary" busy={check.isPending} onClick={() => check.mutate()}>
        {t("check")}
      </Button>
      <ErrorNotice error={check.error} />
    </div>
  );
}
