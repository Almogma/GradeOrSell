"use client";

import { SlidersHorizontal } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { cn } from "@/lib/cn";
import { toPercent, type CardFilters } from "./filters";

type Profit = Pick<CardFilters, "nine" | "ten">;

const grades = [
  { name: "nine", grade: "PSA 9" },
  { name: "ten", grade: "PSA 10" },
] as const;
const suggestions = ["0", "20", "50", "100", "200"] as const;

/** The least profit at PSA 9, at PSA 10 or at both. The button says what is chosen. */
export function ProfitFilter({
  nine,
  ten,
  onChange,
}: Profit & { onChange: (change: Profit) => void }) {
  const t = useTranslations("cards");
  const percentText = usePercentText();
  const [open, setOpen] = useState(false);
  const chosen = { nine, ten };
  const parts = grades
    .filter(({ name }) => chosen[name])
    .map(({ name, grade }) => t("profitFrom", { grade, percent: percentText(chosen[name]) }));
  return (
    <>
      <Button
        variant="secondary"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        className={cn(
          "min-w-0 px-2.5 font-normal max-lg:col-span-full lg:w-auto!",
          parts.length > 0 && "border-action text-action",
        )}
      >
        <SlidersHorizontal size={15} aria-hidden="true" className="shrink-0" />
        <span className="truncate">{parts.join(", ") || t("profit")}</span>
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={t("profit")} description={t("profitIntro")}>
        <ProfitForm
          {...chosen}
          onApply={(change) => {
            onChange(change);
            setOpen(false);
          }}
        />
      </Dialog>
    </>
  );
}

function usePercentText() {
  const format = useFormatter();
  return (percent: string) =>
    format.number(Number(percent) / 100, { style: "percent", maximumFractionDigits: 2 });
}

function ProfitForm({ nine, ten, onApply }: Profit & { onApply: (change: Profit) => void }) {
  const t = useTranslations("cards");
  const percentText = usePercentText();
  const [typed, setTyped] = useState<Profit>({ nine, ten });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onApply({ nine: toPercent(typed.nine), ten: toPercent(typed.ten) });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      {grades.map(({ name, grade }) => (
        <div key={name} role="group" aria-label={grade} className="grid gap-2">
          <TextField
            label={t("profitAtLeast", { grade })}
            value={typed[name]}
            onChange={(event) => setTyped({ ...typed, [name]: event.target.value })}
            placeholder={t("profitAny")}
            inputMode="text"
            pattern="\s*-?\d{1,9}([.,]\d{1,2})?\s*%?\s*"
            title={t("profitFormat")}
            dir="ltr"
          />
          <div className="grid grid-cols-5 gap-1.5">
            {suggestions.map((percent) => {
              const isChosen = toPercent(typed[name]) === percent;
              return (
                <Button
                  key={percent}
                  variant="secondary"
                  aria-pressed={isChosen}
                  className={cn("px-1", isChosen && "border-action text-action")}
                  onClick={() => setTyped({ ...typed, [name]: isChosen ? "" : percent })}
                >
                  <bdi>{percentText(percent)}</bdi>
                </Button>
              );
            })}
          </div>
        </div>
      ))}
      <p className="text-xs text-muted">{t("profitNote")}</p>
      <Button type="submit">{t("profitApply")}</Button>
    </form>
  );
}
