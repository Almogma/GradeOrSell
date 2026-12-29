"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { amount } from "@/features/advice/filters";
import { Verdict } from "@/features/advice/describe";
import { printing, setLabel, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { useSignedMoney } from "@/features/grading/result";
import { api, unwrap, type Submission } from "@/lib/api/client";
import { candidates, useSubmissionChange } from "./queries";

/** Find cards to add, or let a budget choose among those worth grading. */
export function AddCards({ submission: { id, currency } }: { submission: Submission }) {
  const t = useTranslations("submissions");
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const [asked, setAsked] = useState({ q: "", budget: "" });
  const found = useQuery(candidates(id, asked.q, asked.budget));
  const add = useSubmissionChange(id, (ids: string[]) =>
    unwrap(
      api.POST("/api/v1/submissions/{submission_id}/cards", {
        params: { path: { submission_id: id } },
        body: { ids },
      }),
    ),
  );
  const ask = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setAsked({
      q: String(form.get("q")).trim(),
      budget: amount(String(form.get("budget"))),
    });
  };
  const items = found.data?.items ?? [];
  return (
    <section
      aria-labelledby="add-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="add-title" className="font-semibold">
        {t("addTitle")}
      </h2>
      <form
        onSubmit={ask}
        role="search"
        autoComplete="off"
        className="mt-4 grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_auto]"
      >
        <TextField label={t("find")} name="q" type="search" maxLength={100} />
        <TextField
          label={t("budget", { currency })}
          name="budget"
          inputMode="decimal"
          pattern="\d{1,11}([.,]\d{1,4})?"
          dir="ltr"
          hint={t("budgetHint")}
        />
        <Button type="submit" variant="secondary" className="sm:mt-6.5 sm:self-start">
          {t("show")}
        </Button>
      </form>
      {found.isPending && <Skeleton className="mt-4 h-32" />}
      <ErrorNotice error={found.error ?? add.error} />
      {found.data && items.length === 0 && (
        <p className="mt-4 text-muted">{t(asked.budget ? "nothingFits" : "nothingFound")}</p>
      )}
      {asked.budget && found.data && items.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm">
            {t("fits", {
              count: items.length,
              cost: money(found.data.cost, currency) ?? "",
            })}
          </p>
          <Button busy={add.isPending} onClick={() => add.mutate(items.map(({ card }) => card.id))}>
            {t("addAll")}
          </Button>
        </div>
      )}
      <ul className="mt-3 divide-y divide-line">
        {items.map(({ card: owned, copies, result }) => {
          const { card } = owned;
          const gain = result.advice.expectation?.versus_raw;
          return (
            <li key={owned.id} className="flex items-center gap-3 py-2">
              <CardPicture item={owned} />
              <div className="min-w-0 flex-1 text-sm">
                <bdi className="text-base font-semibold break-words">{card.name}</bdi>{" "}
                <bdi className="text-muted">{card.number}</bdi>
                <span className="block break-words text-muted">
                  <bdi>{[setLabel(card), printing(card)].filter(Boolean).join(" · ")}</bdi>
                  {copies > 1 && ` · ${t("copies", { count: copies })}`}
                </span>
                <Verdict category={result.advice.category} />
                {gain && result.currency === currency && (
                  <>
                    {" · "}
                    <bdi>{signed(gain)}</bdi>
                  </>
                )}
              </div>
              <Button
                variant="secondary"
                aria-label={t("addNamed", { name: card.name })}
                busy={add.isPending}
                onClick={() => add.mutate([owned.id])}
              >
                {t("add")}
              </Button>
            </li>
          );
        })}
      </ul>
      {!asked.budget && found.data && found.data.total > items.length && (
        <p className="mt-2 text-sm text-muted">
          {t("more", { shown: items.length, total: found.data.total })}
        </p>
      )}
    </section>
  );
}
