"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { ConvertedNote } from "@/components/converted-note";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, LoadError, Skeleton } from "@/components/ui/notice";
import { currencies, gradingCompanies } from "@/features/cards/options";
import { cardsKey } from "@/features/cards/queries";
import { Attribution } from "@/features/graded-sales/sources";
import { api, unwrap, type GradingAssessment } from "@/lib/api/client";
import {
  hasPriceList,
  isComplete,
  toForm,
  toPlaceholder,
  toScenario,
  withLowerGrade,
  type ScenarioForm,
} from "./form";
import { BulkField, PriceListTable } from "./price-list";
import { cardGrading, gradingPreview } from "./queries";
import { GradingResult, useSignedMoney } from "./result";

/** Would this raw card bring more after grading? Every number that is assumed is the user's. */
export function GradingPanel({ cardId }: { cardId: string }) {
  const t = useTranslations("grading");
  const saved = useQuery(cardGrading(cardId));
  return (
    <section aria-labelledby="grading-title" className="panel p-4">
      <h2 id="grading-title" className="text-lg font-semibold">
        {t("title")}
      </h2>
      <p className="mt-1 mb-5 text-sm text-muted">{t("intro")}</p>
      {saved.isPending && <Skeleton className="h-64" />}
      {saved.isError && <LoadError error={saved.error} />}
      {saved.data && <Simulator cardId={cardId} initial={saved.data} />}
    </section>
  );
}

function useDebounced<T>(value: T, delay = 250): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return settled;
}

function Simulator({ cardId, initial }: { cardId: string; initial: GradingAssessment }) {
  const t = useTranslations();
  const client = useQueryClient();
  const [form, setForm] = useState(() => toForm(initial.scenario));
  const settled = useDebounced(form);
  const preview = useQuery({
    ...gradingPreview(cardId, toScenario(settled)),
    enabled: isComplete(settled),
  });
  const assessment = preview.data ?? initial;
  const save = useMutation({
    mutationFn: () =>
      unwrap(
        api.PUT("/api/v1/cards/{card_id}/grading", {
          params: { path: { card_id: cardId } },
          body: toScenario(form),
        }),
      ),
    onSuccess: async (result) => {
      client.setQueryData(cardGrading(cardId).queryKey, result);
      await Promise.all(
        [
          "advice",
          "opportunities",
          "graded-prices",
          "worth-grading",
          "worth-selling",
          "usual-costs",
        ].map((part) => client.invalidateQueries({ queryKey: [...cardsKey, part] })),
      );
    },
  });
  const change = (part: Partial<ScenarioForm>) => {
    save.reset();
    setForm((current) => ({ ...current, ...part }));
  };
  // What is used when the field is empty: the estimate, or else recorded sales.
  const estimate =
    // A new currency shows nothing until its amounts are here.
    assessment.scenario.currency === form.currency
      ? (assessment.estimate?.amount ??
        assessment.sales.find(({ condition }) => condition === "near_mint")?.value)
      : undefined;

  const isListed = hasPriceList(form.company) && form.grading_fee.trim() === "";
  const listed = assessment.scenario.currency === form.currency ? assessment.fee : null;

  const amount = (
    name: "raw_value" | "grading_fee" | "sending" | "shipping" | "other_costs" | "selling_fixed",
    options: { hint?: string; placeholder?: string | undefined } = {},
  ) => (
    <TextField
      label={t(`grading.${name}`)}
      value={form[name]}
      onChange={(event) => change({ [name]: event.target.value })}
      inputMode="decimal"
      dir="ltr"
      {...options}
    />
  );

  return (
    <form
      autoComplete="off"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      {assessment.rate_day && (
        <p className="mb-4 text-sm text-muted">
          <ConvertedNote day={assessment.rate_day} />
        </p>
      )}
      <fieldset className="grid gap-4 sm:grid-cols-3">
        <legend className="mb-3 text-sm font-semibold text-muted">{t("grading.costs")}</legend>
        <SelectField
          label={t("cards.company")}
          value={form.company}
          onChange={(event) => change({ company: event.target.value as ScenarioForm["company"] })}
        >
          {gradingCompanies.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.currency")}
          value={form.currency}
          onChange={(event) => change({ currency: event.target.value as ScenarioForm["currency"] })}
        >
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        {amount("raw_value", {
          placeholder: toPlaceholder(estimate),
          hint: t(estimate ? "grading.rawFromEstimate" : "grading.rawByHand"),
        })}
        {amount("grading_fee", {
          placeholder: isListed ? toPlaceholder(listed?.amount) : undefined,
          ...(isListed && {
            hint: listed ? t("fees.level", { level: listed.level }) : t("fees.empty"),
          }),
        })}
        {amount("sending", { hint: t("grading.sendingHint") })}
        {amount("shipping", { hint: t("grading.shippingHint") })}
        {amount("other_costs", { hint: t("grading.otherHint") })}
        <TextField
          label={t("grading.selling_rate")}
          value={form.selling_rate}
          onChange={(event) => change({ selling_rate: event.target.value })}
          inputMode="decimal"
          dir="ltr"
          hint={t("grading.sellingRateHint")}
        />
        {amount("selling_fixed", { hint: t("grading.sellingFixedHint") })}
      </fieldset>
      {isListed && (
        <div className="mt-4 grid gap-2">
          <BulkField
            checked={form.has_bulk}
            onChange={(event) => change({ has_bulk: event.target.checked })}
          />
          <PriceListTable />
        </div>
      )}

      <Outcomes form={form} assessment={assessment} onChange={change} />
      <ErrorNotice error={preview.error} />
      <GradingResult assessment={assessment} currency={form.currency} company={form.company} />

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Button
          type="submit"
          variant="secondary"
          disabled={!isComplete(form)}
          busy={save.isPending}
        >
          {t("grading.save")}
        </Button>
        <p role="status" className="text-sm font-medium text-good">
          {save.isSuccess ? t("cards.saved") : ""}
        </p>
        <ErrorNotice error={save.error} />
      </div>
    </form>
  );
}

const cell =
  "min-h-control w-full min-w-0 rounded-md border border-control/70 bg-surface px-2 text-sm hover:border-control text-ink";

function Outcomes({
  form,
  assessment,
  onChange,
}: {
  form: ScenarioForm;
  assessment: GradingAssessment;
  onChange: (part: Partial<ScenarioForm>) => void;
}) {
  const t = useTranslations("grading");
  const signed = useSignedMoney(form.currency);
  const set = (index: number, part: Partial<ScenarioForm["outcomes"][number]>) =>
    onChange({
      outcomes: form.outcomes.map((item, at) => (at === index ? { ...item, ...part } : item)),
    });
  // An answer for another set of grades would land in the wrong rows.
  const results =
    assessment.scenario.outcomes.length === form.outcomes.length
      ? assessment.result?.outcomes
      : undefined;
  // What is used when the field is empty.
  const standIn = (grade: string | null) =>
    grade === null
      ? assessment.raw_value
      : assessment.scenario.company === form.company
        ? assessment.graded.find((item) => item.grade === grade)?.value
        : undefined;
  const extra = (index: number) =>
    results && Number(assessment.upcharges[index]) > 0
      ? toPlaceholder(assessment.upcharges[index])
      : undefined;
  const total = assessment.result && Number(assessment.result.odds_total) * 100;
  const lowest = form.outcomes.findLast(({ grade }) => grade !== null)?.grade;
  return (
    <fieldset className="mt-6">
      <legend className="text-sm font-semibold text-muted">{t("outcomes")}</legend>
      <p className="mt-1 mb-3 text-sm text-muted">{t("outcomesHint")}</p>
      <table className="w-full table-fixed text-sm">
        <thead className="text-start text-muted">
          <tr>
            <th scope="col" className="pe-2 pb-2 text-start text-xs font-medium">
              {t("grade")}
            </th>
            <th scope="col" className="pe-2 pb-2 text-start text-xs font-medium">
              {t("value")}
            </th>
            <th scope="col" className="pe-2 pb-2 text-start text-xs font-medium">
              {t("probability")}
            </th>
            <th scope="col" className="pb-2 text-end text-xs font-medium">
              {t("versusRaw")}
            </th>
          </tr>
        </thead>
        <tbody>
          {form.outcomes.map((item, index) => {
            const name = item.grade ? `${form.company} ${item.grade}` : t("noGrade");
            return (
              <tr key={item.grade ?? "none"}>
                <th scope="row" className="py-1 pe-2 text-start font-medium wrap-anywhere">
                  {item.grade ? <bdi>{name}</bdi> : name}
                </th>
                <td className="py-1 pe-2">
                  <input
                    aria-label={t("valueOf", { grade: name })}
                    className={cell}
                    value={item.value}
                    placeholder={toPlaceholder(standIn(item.grade))}
                    onChange={(event) => set(index, { value: event.target.value })}
                    inputMode="decimal"
                    dir="ltr"
                  />
                </td>
                <td className="py-1 pe-2">
                  <input
                    aria-label={t("probabilityOf", { grade: name })}
                    className={cell}
                    value={item.probability}
                    onChange={(event) => set(index, { probability: event.target.value })}
                    inputMode="decimal"
                    dir="ltr"
                  />
                </td>
                <td className="py-1 text-end font-semibold">
                  <bdi>{signed(results?.[index]?.versus_raw) ?? "–"}</bdi>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <Attribution keys={assessment.graded.map((item) => item.source)} />
      <details className="mt-2 text-sm">
        <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
          {t("upcharges")}
        </summary>
        <p className="mb-3 text-muted">{t("upchargesHint")}</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {form.outcomes.map(
            (item, index) =>
              item.grade && (
                <TextField
                  key={item.grade}
                  label={<bdi>{`${form.company} ${item.grade}`}</bdi>}
                  value={item.upcharge}
                  placeholder={extra(index)}
                  onChange={(event) => set(index, { upcharge: event.target.value })}
                  inputMode="decimal"
                  dir="ltr"
                />
              ),
          )}
        </div>
      </details>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-4">
        {lowest !== "1" && (
          <Button variant="quiet" onClick={() => onChange(withLowerGrade(form))}>
            {t("addGrade")}
          </Button>
        )}
        {total !== undefined && total !== null && total !== 100 && (
          <p className="text-sm text-muted">{t("oddsTotal", { total })}</p>
        )}
      </div>
    </fieldset>
  );
}
