"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useId, useRef, useState, type KeyboardEvent } from "react";
import { CardLine } from "@/features/cards/card-line";
import { useCopyState, useMoney } from "@/features/cards/describe";
import { api, unwrap, type SharedValues } from "@/lib/api/client";
import { errorKey } from "@/lib/api/error";
import { cn } from "@/lib/cn";
import { toAmount, type Saved } from "./amounts";
import { refreshOthers, type MissingRow } from "./queries";

/** One printing and what each copy of it cost. Leaving the field saves, Enter goes on. */
export function PriceRow({
  row,
  valueCurrency,
  currency: chosenCurrency,
  saved,
  isChosen,
  onChoose,
  onSaved,
}: {
  row: MissingRow;
  /** Of the value. */
  valueCurrency: string;
  /** What the user pays in. */
  currency: string;
  saved: Saved | undefined;
  isChosen: boolean;
  onChoose: () => void;
  /** Undefined when the price was taken away again. */
  onSaved: (saved: Saved | undefined) => void;
}) {
  const t = useTranslations();
  const money = useMoney();
  const copyState = useCopyState();
  const client = useQueryClient();
  const noteId = useId();
  const [isWrong, setWrong] = useState(false);
  // What was sent last, so that leaving the field again does not send it twice.
  const sent = useRef<string | null>(null);
  const { card, ids } = row;
  // Expenses that are known already have a currency, and the price must have the same one.
  const own = card.copy_info.currency;
  const currency = own ?? saved?.currency ?? chosenCurrency;
  const save = useMutation({
    mutationFn: (amount: string | null) => {
      const change = { price: amount, ...(own ? {} : { currency: amount && currency }) };
      return unwrap(
        // The currency is one of the options, and the API checks it.
        api.POST("/api/v1/cards/change", { body: { ids, change: change as SharedValues } }),
      );
    },
    onSuccess: (_, amount) => {
      onSaved(amount === null ? undefined : { amount, currency });
      return refreshOthers(client);
    },
    onError: () => {
      sent.current = null;
    },
  });
  const commit = (text: string) => {
    const amount = text.trim() === "" ? null : toAmount(text);
    const isInvalid = text.trim() !== "" && amount === null;
    setWrong(isInvalid);
    if (isInvalid || amount === (sent.current ?? saved?.amount ?? null)) return;
    sent.current = amount;
    save.mutate(amount);
  };
  const goOn = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const fields = [...document.querySelectorAll<HTMLInputElement>("input[data-price]")];
    const next = fields[fields.indexOf(event.currentTarget) + 1];
    // Losing the focus saves.
    if (next) next.focus();
    else event.currentTarget.blur();
  };
  const name = [card.card.name, card.card.number].filter(Boolean).join(" ");
  const value = money(row.value, valueCurrency);
  const note = isWrong
    ? t("purchases.wrongAmount")
    : save.isError
      ? t(`errors.${errorKey(save.error)}`)
      : null;
  return (
    <li
      className={cn(
        "grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-3 gap-y-2 px-4 py-2.5 sm:grid-cols-[auto_minmax(0,40rem)_auto] sm:justify-between xl:justify-start xl:gap-x-6",
        isChosen && "bg-action-soft",
      )}
    >
      <label className="grid size-8 place-items-center pointer-coarse:size-control">
        <span className="sr-only">{t("purchases.choose", { name })}</span>
        <input
          type="checkbox"
          className="size-4 accent-action"
          checked={isChosen}
          disabled={saved !== undefined}
          onChange={onChoose}
        />
      </label>
      <Link href={`/cards/${card.id}`} className="min-w-0 hover:underline">
        <CardLine card={card} copies={ids.length} />
      </Link>
      <div className="col-start-2 grid justify-items-start gap-1 sm:col-start-3 sm:justify-items-end">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <p className="text-xs text-muted sm:w-32 sm:text-end">
            {card.copy_info.grading_company && <bdi className="block">{copyState(card)}</bdi>}
            {value ? (
              <>
                {t("purchases.worth")} <bdi className="font-medium text-ink">{value}</bdi>
              </>
            ) : (
              t("purchases.noValue")
            )}
          </p>
          <div className="flex items-center gap-2">
            <input
              data-price
              type="text"
              inputMode="decimal"
              enterKeyHint="next"
              dir="ltr"
              autoComplete="off"
              maxLength={20}
              placeholder={t("purchases.paid")}
              defaultValue={saved?.amount ?? ""}
              aria-label={t(ids.length > 1 ? "purchases.priceOfEach" : "purchases.priceOf", {
                name,
              })}
              aria-invalid={note ? true : undefined}
              aria-describedby={note ? noteId : undefined}
              onKeyDown={goOn}
              onBlur={(event) => commit(event.currentTarget.value)}
              className="min-h-control w-28 rounded-md border border-control bg-surface px-2.5 text-end text-sm placeholder:text-muted hover:border-ink/50 aria-invalid:border-danger"
            />
            <span className="w-9 text-xs text-muted">{currency}</span>
            <span role="status" className="grid size-5 place-items-center">
              {save.isPending ? (
                <LoaderCircle size={16} className="animate-spin text-muted" aria-hidden="true" />
              ) : (
                saved && (
                  <>
                    <Check size={17} className="text-good" aria-hidden="true" />
                    <span className="sr-only">{t("purchases.saved")}</span>
                  </>
                )
              )}
            </span>
          </div>
        </div>
        {note ? (
          <p id={noteId} role="alert" className="text-xs text-danger">
            {note}
          </p>
        ) : (
          ids.length > 1 && (
            <p className="text-xs text-muted">{t("purchases.forEach", { count: ids.length })}</p>
          )
        )}
      </div>
    </li>
  );
}
