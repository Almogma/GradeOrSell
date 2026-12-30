"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type CollectedSales, type SalesEntry } from "@/lib/api/client";
import { compareEntries } from "./entries";
import { isWaitingList } from "./queries";

const option =
  "min-h-control min-w-0 flex-1 rounded-md border border-control/70 bg-surface px-3 py-2 text-start hover:border-control hover:bg-raised aria-disabled:cursor-progress aria-disabled:opacity-60";

type Props = {
  cardId: string;
  /** Its slug. */
  game: string;
  result: CollectedSales;
  onChosen: () => void;
};

/**
 * One press says which entry this printing is. Its sales come with the next hourly run, so that
 * many cards can be answered in a row without waiting for the source. An answered card keeps its
 * place: if the next one moved there, a second press would answer it by accident.
 */
export function QuickChoice({ cardId, game, result, onChosen }: Props) {
  const t = useTranslations("gradedSales");
  const client = useQueryClient();
  const [isOpen, setOpen] = useState(true);
  const entries = result.candidates;
  const { shared, own } = compareEntries(entries);
  const nameOf = (entry: SalesEntry) =>
    [entry.print && t(`print_${entry.print}`), ...own(entry)].filter(Boolean).join(" · ") ||
    t("regular");
  const choose = useMutation({
    mutationFn: (entry: SalesEntry | null) =>
      unwrap(
        api.PUT("/api/v1/cards/{card_id}/graded-sales", {
          params: { path: { card_id: cardId } },
          body: { external_id: entry?.external_id ?? null },
        }),
      ),
    onSuccess: () => {
      setOpen(false);
      onChosen();
    },
    onSettled: () =>
      client.invalidateQueries({
        queryKey: cardsKey,
        predicate: ({ queryKey }) => !isWaitingList(queryKey),
      }),
  });
  const press = (entry: SalesEntry | null) => {
    if (!choose.isPending) choose.mutate(entry);
  };
  const isBusy = choose.isPending || undefined;
  if (!isOpen)
    return (
      <div role="status" className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 flex-1">
          {t.rich("chosen", {
            entry: () => (
              <bdi className="font-medium">
                {choose.variables ? nameOf(choose.variables) : t("noneOfThese")}
              </bdi>
            ),
          })}
        </p>
        {/* The pressed button is gone. The keyboard goes on from here. */}
        <Button variant="secondary" autoFocus onClick={() => setOpen(true)}>
          {t("changeChoice")}
        </Button>
      </div>
    );
  return (
    <div role="group" aria-label={t("choose")}>
      {shared.length > 0 && (
        <p className="mb-2 text-xs text-muted">
          {t.rich("differs", { words: () => <bdi>{shared.join(" · ")}</bdi> })}
        </p>
      )}
      {entries.some((entry) => entry.print) && (
        <p className="mb-2 text-xs text-muted">
          {t("printHint")}{" "}
          {game === "one-piece" && (
            <a
              href="https://en.onepiece-cardgame.com/rules/errata_card/"
              target="_blank"
              rel="noreferrer"
              className="text-action hover:underline"
            >
              {t("printList")}
            </a>
          )}
        </p>
      )}
      <ul className="grid gap-2">
        {entries.map((entry) => (
          <li key={entry.external_id} className="flex items-center gap-1">
            <button
              type="button"
              className={option}
              aria-disabled={isBusy}
              onClick={() => press(entry)}
            >
              <bdi className="block font-medium wrap-anywhere">{nameOf(entry)}</bdi>
              <Facts entry={entry} />
            </button>
            {entry.url && (
              <a
                href={entry.url}
                target="_blank"
                rel="noreferrer"
                aria-label={t("look", { name: nameOf(entry) })}
                className="grid size-control shrink-0 place-items-center text-action"
              >
                <ExternalLink size={17} aria-hidden="true" />
              </a>
            )}
          </li>
        ))}
        <li className="flex">
          <button
            type="button"
            className={option}
            aria-disabled={isBusy}
            onClick={() => press(null)}
          >
            {t("noneOfThese")}
          </button>
        </li>
      </ul>
      <ErrorNotice error={choose.error} />
    </div>
  );
}

function Facts({ entry }: { entry: SalesEntry }) {
  const t = useTranslations("gradedSales");
  const money = useMoney();
  const value = money(entry.ten_value, "USD");
  return (
    <span className="block text-xs text-muted">
      {[
        value && t("tenValue", { value }),
        entry.graded > 0 && t("graded", { count: entry.graded }),
        t("sales", { count: entry.sales }),
      ]
        .filter(Boolean)
        .join(" · ")}
    </span>
  );
}
