"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { useLanguageName } from "@/features/cards/describe";
import { cn } from "@/lib/cn";
import {
  amountAt,
  budgetOf,
  budgets,
  markets,
  periods,
  risks,
  STEPS,
  stepOf,
  type Choices,
} from "./choices";

/** So that dragging and typing do not ask at every step. */
const REST = 350;

/** How much, how careful, how long and of which game. */
export function BudgetPicker({
  choices,
  currency,
  isPaused = false,
  onChange,
}: {
  choices: Choices;
  currency: string;
  /** Risk and period choose recommended cards only, so they go away with them. */
  isPaused?: boolean;
  onChange: (change: Partial<Choices>) => void;
}) {
  const t = useTranslations("intelligence");
  const format = useFormatter();
  const language = useLanguageName();
  const id = useId();
  const [draft, setDraft] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const amount = draft === null ? choices.budget : budgetOf(draft);
  const whole = (value: number) =>
    format.number(value, { style: "currency", currency, maximumFractionDigits: 0 });
  const pick = (text: string) => {
    setDraft(text);
    clearTimeout(timer.current);
    const budget = budgetOf(text);
    if (budget === undefined) return;
    timer.current = setTimeout(() => {
      onChange({ budget });
      setDraft(null);
    }, REST);
  };
  return (
    <section aria-label={t("budget")} className="mb-4 grid gap-3 panel px-4 py-3">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="grid gap-1">
          <label htmlFor={id} className="text-xs font-medium">
            {t("budgetIn", { currency })}
          </label>
          <input
            id={id}
            inputMode="decimal"
            autoComplete="off"
            maxLength={10}
            value={draft ?? String(choices.budget)}
            aria-invalid={amount === undefined}
            aria-describedby={`${id}-note`}
            onChange={(event) => pick(event.target.value.replace(",", "."))}
            className="min-h-11 w-36 rounded-md border border-control bg-surface px-2.5 text-2xl font-semibold tabular-nums aria-invalid:border-danger"
          />
        </div>
        <div className="min-w-56 grow basis-80">
          <div role="group" aria-label={t("presets")} className="flex flex-wrap gap-1.5">
            {budgets.map((budget) => (
              <button
                key={budget}
                type="button"
                aria-pressed={budget === amount}
                onClick={() => pick(String(budget))}
                className={cn(
                  "min-h-8 rounded-md border px-2.5 text-sm tabular-nums transition-colors pointer-coarse:min-h-11",
                  budget === amount
                    ? "border-action bg-action-soft text-action"
                    : "border-line hover:border-control",
                )}
              >
                <bdi>{whole(budget)}</bdi>
              </button>
            ))}
          </div>
          <input
            type="range"
            aria-label={t("slider")}
            min={0}
            max={STEPS}
            value={stepOf(amount ?? choices.budget)}
            aria-valuetext={whole(amount ?? choices.budget)}
            onChange={(event) => pick(String(amountAt(Number(event.target.value))))}
            className="h-11 w-full accent-action"
          />
        </div>
      </div>
      <p
        id={`${id}-note`}
        className={cn("text-xs", amount === undefined ? "text-danger" : "text-muted")}
      >
        {t(amount === undefined ? "budgetWrong" : "budgetNote")}
      </p>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3 border-t border-line pt-3">
        {!isPaused && (
          <>
            <Choice label={t("risk")}>
              <Segmented
                label={t("risk")}
                value={choices.risk}
                options={risks.map((risk) => ({ value: risk, label: t(`risk_${risk}`) }))}
                onChange={(risk) => onChange({ risk })}
              />
            </Choice>
            <Choice label={t("hold")}>
              <Segmented
                label={t("hold")}
                value={choices.weeks}
                options={periods.map((weeks) => ({ value: weeks, label: t(`weeks_${weeks}`) }))}
                onChange={(weeks) => onChange({ weeks })}
              />
            </Choice>
          </>
        )}
        <Choice label={t("market")}>
          <Select
            label={t("market")}
            value={choices.market}
            isActive={choices.market !== ""}
            onChange={(event) => onChange({ market: event.target.value as Choices["market"] })}
          >
            <option value="">{t("allMarkets")}</option>
            {markets.map((market) => (
              <option key={market} value={market}>
                {t(market.startsWith("pokemon") ? "pokemon" : "onePiece")},{" "}
                {language(market.endsWith("ja") ? "ja" : "en")}
              </option>
            ))}
          </Select>
        </Choice>
      </div>
      {!isPaused && <p className="text-xs text-pretty text-muted">{t(`about_${choices.risk}`)}</p>}
    </section>
  );
}

function Choice({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-1">
      <span aria-hidden="true" className="text-xs font-medium">
        {label}
      </span>
      {children}
    </div>
  );
}
