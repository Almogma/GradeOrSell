"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { useLanguageName } from "@/features/cards/describe";
import { currencies, languages } from "@/features/cards/options";
import { api, unwrap, type ImportPlan, type ImportReview } from "@/lib/api/client";
import { Changes } from "./changes";
import { assignColumn, fieldOf, type FieldName } from "./fields";
import messages from "@/messages/en.json";
import { Numbers } from "./numbers";
import { importJob, importReview } from "./queries";

const fieldNames = Object.keys(messages.importFields) as FieldName[];

export function ReviewView({ review }: { review: ImportReview }) {
  const t = useTranslations("imports");
  const format = useFormatter();
  const router = useRouter();
  const client = useQueryClient();
  const { job, plan, report } = review;
  const params = { path: { job_id: job.id } };

  const change = useMutation({
    mutationFn: (next: Partial<ImportPlan>) =>
      unwrap(api.PUT("/api/v1/imports/{job_id}/plan", { params, body: { ...plan, ...next } })),
    onSuccess: (updated) => client.setQueryData(importReview(job.id).queryKey, updated),
  });
  const commit = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/imports/{job_id}/commit", {
          params,
          body: {
            expected_copies: report.added,
            expected_changes: review.changes_fingerprint,
          },
        }),
      ),
    onSuccess: async (saved) => {
      client.setQueryData(importJob(job.id).queryKey, saved);
      // Cards, collections and the list of imports are all out of date now.
      await client.invalidateQueries();
    },
    // The numbers on this page are no longer right, so fetch the current ones.
    onError: () => client.invalidateQueries({ queryKey: importReview(job.id).queryKey }),
  });
  const discard = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/imports/{job_id}", { params })),
    onSuccess: async () => {
      router.push("/import");
      client.removeQueries({ queryKey: importJob(job.id).queryKey });
      await client.invalidateQueries({ queryKey: ["imports", "list"] });
    },
  });
  // Only our own export names the copies.
  const isOwnExport = "copy_id" in (plan.mapping ?? {});
  const isBusy = change.isPending || commit.isPending;

  return (
    <div className="grid gap-8">
      <div>
        <h1 className="label-type text-3xl break-words">
          <bdi>{job.filename}</bdi>
        </h1>
        {review.imported_before_at && (
          <p className="mt-2 text-muted">
            {t("before", {
              date: format.dateTime(new Date(review.imported_before_at), { dateStyle: "long" }),
            })}
          </p>
        )}
      </div>

      <div aria-live="polite" aria-busy={isBusy}>
        <Numbers
          figures={[
            { label: t("willAdd"), value: report.added, strong: true },
            { label: t("have"), value: report.present },
            isOwnExport
              ? { label: t("willChange"), value: report.changed, strong: true }
              : { label: t("countedOnce"), value: report.in_other_list },
            { label: t("problems"), value: report.rows.problem ?? 0 },
          ]}
        />
      </div>
      <ErrorNotice error={change.error ?? commit.error ?? discard.error} />

      <Problems
        problems={review.problems}
        busy={isBusy}
        onCorrect={(line, field, value) =>
          change.mutate({
            corrections: {
              ...plan.corrections,
              [line]: { ...plan.corrections?.[line], [field]: value },
            },
          })
        }
      />
      {isOwnExport && (
        <Changes review={review} busy={isBusy} onChange={(next) => change.mutate(next)} />
      )}
      {report.added > 0 && <Samples samples={review.samples} />}
      <Settings review={review} busy={isBusy} onChange={(next) => change.mutate(next)} />
      <Columns review={review} busy={isBusy} onChange={(mapping) => change.mutate({ mapping })} />

      <div className="sticky bottom-20 flex flex-wrap gap-3 rounded-xl border border-line bg-surface p-3 shadow-lg md:bottom-4">
        <Button
          disabled={report.added + report.changed === 0}
          busy={isBusy}
          onClick={() => commit.mutate()}
        >
          {report.changed === 0
            ? t("commit", { count: report.added })
            : report.added === 0
              ? t("commitChanges", { count: report.changed })
              : t("commitBoth", { added: report.added, changed: report.changed })}
        </Button>
        <Button variant="quiet" busy={discard.isPending} onClick={() => discard.mutate()}>
          {t("discard")}
        </Button>
      </div>
    </div>
  );
}

function Problems({
  problems,
  busy,
  onCorrect,
}: {
  problems: ImportReview["problems"];
  busy: boolean;
  onCorrect: (line: number, field: FieldName, value: string) => void;
}) {
  const t = useTranslations();
  if (problems.length === 0) return null;
  return (
    <section>
      <h2 className="label-type text-xl">{t("imports.problems")}</h2>
      <p className="mt-1 mb-4 text-muted">{t("imports.skipNote")}</p>
      <ul className="grid gap-3">
        {problems.map(({ line, issues, values, conflicting_name }) => {
          const field = fieldOf[issues[0]!];
          const onSubmit = (event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            onCorrect(line, field, String(new FormData(event.currentTarget).get("value")));
          };
          return (
            <li key={line} className="rounded-xl border border-line bg-surface p-4">
              <p className="text-sm text-muted">
                {t("imports.line", { line })} ·{" "}
                <bdi>
                  {[values.set_name, values.number, values.name].filter(Boolean).join(" · ")}
                </bdi>
              </p>
              <p className="mt-1 font-semibold">
                {issues.map((issue) => t(`issues.${issue}`)).join(". ")}
              </p>
              {conflicting_name && (
                <p className="text-sm">{t("imports.conflict", { name: conflicting_name })}</p>
              )}
              <form onSubmit={onSubmit} className="mt-3 flex flex-wrap items-end gap-3">
                <div className="min-w-0 flex-1 sm:max-w-sm">
                  <TextField
                    label={t(`importFields.${field}`)}
                    name="value"
                    defaultValue={values[field] ?? ""}
                    autoComplete="off"
                    dir="auto"
                  />
                </div>
                <Button type="submit" variant="secondary" busy={busy}>
                  {t("imports.apply")}
                </Button>
              </form>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Samples({ samples }: { samples: ImportReview["samples"] }) {
  const t = useTranslations();
  const languageName = useLanguageName();
  if (samples.length === 0) return null;
  return (
    <section>
      <h2 className="label-type mb-3 text-xl">{t("imports.sample")}</h2>
      <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
        {samples.slice(0, 8).map((row) => (
          <li key={row.line} className="grid gap-x-4 px-4 py-3 sm:grid-cols-2">
            <span className="min-w-0 break-words">
              <span className="font-semibold">{row.quantity} × </span>
              <bdi className="font-semibold">{row.name}</bdi>{" "}
              <bdi className="text-sm text-muted">{row.number}</bdi>
            </span>
            <span className="text-sm text-muted sm:text-end">
              <bdi>
                {[
                  row.set_name,
                  languageName(row.language),
                  row.artwork !== "Standard" && row.artwork,
                  row.detail,
                  row.grading_company &&
                    [row.grading_company, row.grade, row.grade_label].filter(Boolean).join(" "),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </bdi>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Settings({
  review: { plan, collections },
  busy,
  onChange,
}: {
  review: ImportReview;
  busy: boolean;
  onChange: (next: Partial<ImportPlan>) => void;
}) {
  const t = useTranslations("imports");
  const languageName = useLanguageName();
  const currencyNames = new Intl.DisplayNames(useLocale(), { type: "currency" });
  const mapping = plan.mapping ?? {};
  return (
    <fieldset disabled={busy} className="grid gap-5 sm:grid-cols-2">
      <legend className="label-type mb-4 text-xl">{t("settings")}</legend>
      {collections.length > 1 && (
        <SelectField
          label={t("overview")}
          hint={t("overviewHint")}
          value={plan.overview ?? ""}
          onChange={(event) => onChange({ overview: event.target.value || null })}
        >
          <option value="">{t("noOverview")}</option>
          {collections.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </SelectField>
      )}
      {!("collection" in mapping) && (
        <TextField
          key={plan.default_collection}
          label={t("defaultCollection")}
          defaultValue={plan.default_collection}
          maxLength={120}
          required
          onBlur={(event) => {
            const name = event.target.value.trim();
            if (name && name !== plan.default_collection) onChange({ default_collection: name });
          }}
        />
      )}
      <SelectField
        label={t("defaultLanguage")}
        value={plan.default_language}
        onChange={(event) =>
          onChange({ default_language: event.target.value as ImportPlan["default_language"] })
        }
      >
        {languages.map((code) => (
          <option key={code} value={code}>
            {languageName(code)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("fileCurrency")}
        value={plan.currency}
        onChange={(event) => onChange({ currency: event.target.value as ImportPlan["currency"] })}
      >
        {currencies.map((code) => (
          <option key={code} value={code}>
            {code} · {currencyNames.of(code)}
          </option>
        ))}
      </SelectField>
      <CheckField
        label={t("zeroCost")}
        checked={plan.zero_cost_is_unknown}
        onChange={(event) => onChange({ zero_cost_is_unknown: event.target.checked })}
      />
      {"condition" in mapping && (
        <CheckField
          label={t("ignoreCondition")}
          hint={t("ignoreConditionHint")}
          checked={plan.ignore_condition}
          onChange={(event) => onChange({ ignore_condition: event.target.checked })}
        />
      )}
    </fieldset>
  );
}

function Columns({
  review: { job, plan, example_cells: examples },
  busy,
  onChange,
}: {
  review: ImportReview;
  busy: boolean;
  onChange: (mapping: Record<string, number>) => void;
}) {
  const t = useTranslations();
  const mapping = plan.mapping ?? {};
  const fieldAt = (index: number) => fieldNames.find((name) => mapping[name] === index) ?? "";
  return (
    <details className="rounded-xl border border-line bg-surface">
      <summary className="label-type cursor-pointer px-5 py-4 text-lg">
        {t("imports.columns")}
      </summary>
      <div className="px-5 pb-5">
        <p className="mb-2 text-muted">{t("imports.columnsHint")}</p>
        <p className="mb-5 text-muted">{t("imports.marketNote")}</p>
        <ul className="grid gap-5 sm:grid-cols-2">
          {job.columns.map((column, index) => (
            <li key={index}>
              <SelectField
                label={<bdi>{column || index + 1}</bdi>}
                hint={examples.map((row) => row[index]).filter(Boolean)[0]}
                value={fieldAt(index)}
                disabled={busy}
                onChange={(event) =>
                  onChange(assignColumn(mapping, index, event.target.value as FieldName | ""))
                }
              >
                <option value="">{t("imports.ignored")}</option>
                {fieldNames.map((name) => (
                  <option key={name} value={name}>
                    {t(`importFields.${name}`)}
                  </option>
                ))}
              </SelectField>
            </li>
          ))}
        </ul>
      </div>
    </details>
  );
}
