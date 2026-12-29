"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type CollectedSales, type SalesEntry } from "@/lib/api/client";

const NONE = "none";

/** A person says which entry of the source this printing is. Its sales are fetched at once. */
export function EntryChooser({ cardId, result }: { cardId: string; result: CollectedSales }) {
  const t = useTranslations("gradedSales");
  const group = useId();
  const client = useQueryClient();
  const [choice, setChoice] = useState<string>();
  const choose = useMutation({
    mutationFn: async (external_id: string | null) => {
      const params = { path: { card_id: cardId } };
      await unwrap(
        api.PUT("/api/v1/cards/{card_id}/graded-sales", { params, body: { external_id } }),
      );
      if (external_id !== null)
        await unwrap(api.POST("/api/v1/cards/{card_id}/graded-sales/check", { params }));
    },
    onSuccess: () => setChoice(undefined),
    // The choice is kept, even when the source gave no answer after it. All copies of this
    // printing change, and so does the advice.
    onSettled: () => client.invalidateQueries({ queryKey: cardsKey }),
  });
  const entries = [...(result.entry ? [result.entry] : []), ...result.candidates];
  if (entries.length === 0) return null;
  const current = result.entry?.external_id ?? (result.status === "none" ? NONE : undefined);
  const selected = choice ?? current;
  return (
    <>
      <fieldset>
        <legend className="sr-only">{t("choose")}</legend>
        <div className="max-h-96 overflow-y-auto">
          {entries.map((entry) => (
            <div
              key={entry.external_id}
              className="flex min-h-control items-center gap-3 border-t border-line"
            >
              <label className="flex min-w-0 flex-1 items-center gap-3 py-2">
                <input
                  type="radio"
                  name={group}
                  className="size-4 shrink-0 accent-action"
                  checked={selected === entry.external_id}
                  onChange={() => setChoice(entry.external_id)}
                />
                <span className="min-w-0 flex-1">
                  <bdi className="block wrap-anywhere">{describeEntry(entry)}</bdi>
                  <span className="block text-muted">{t("sales", { count: entry.sales })}</span>
                </span>
              </label>
              <a
                href={entry.url}
                target="_blank"
                rel="noreferrer"
                aria-label={t("look", { name: describeEntry(entry) })}
                className="grid size-control shrink-0 place-items-center text-action"
              >
                <ExternalLink size={17} aria-hidden="true" />
              </a>
            </div>
          ))}
        </div>
        <label className="flex min-h-control items-center gap-3 border-t border-line py-2">
          <input
            type="radio"
            name={group}
            className="size-4 shrink-0 accent-action"
            checked={selected === NONE}
            onChange={() => setChoice(NONE)}
          />
          {t("noneOfThese")}
        </label>
      </fieldset>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          disabled={choice === undefined || choice === current}
          busy={choose.isPending}
          onClick={() => choose.mutate(choice === NONE ? null : (choice ?? null))}
        >
          {t("confirm")}
        </Button>
        <ErrorNotice error={choose.error} />
      </div>
    </>
  );
}

/** The words of the label on the slab. */
export function describeEntry({ title, number, set_name, variety }: SalesEntry): string {
  return [title, number, set_name, variety].filter(Boolean).join(" · ");
}
