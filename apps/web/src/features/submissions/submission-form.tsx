"use client";

import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextAreaField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { currencies, gradingCompanies } from "@/features/cards/options";
import { AMOUNT, plainAmount } from "@/lib/amounts";
import type { Submission, SubmissionInput } from "@/lib/api/client";

export const statuses = [
  "under_review",
  "ready",
  "shipped",
  "received",
  "grading",
  "completed",
  "returned",
] as const satisfies readonly Submission["status"][];

/** Everything about a submission except its cards. A new one asks only for the basics. */
export function SubmissionForm({
  submission,
  defaultCurrency,
  onSubmit,
  busy,
  error,
}: {
  submission?: Submission;
  defaultCurrency?: string;
  onSubmit: (value: SubmissionInput) => void;
  busy: boolean;
  error: unknown;
}) {
  const t = useTranslations();
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    // The lists hold only values that the API knows, and it checks them again.
    onSubmit({
      name: text("name"),
      company: text("company") as NonNullable<SubmissionInput["company"]>,
      currency: text("currency") as SubmissionInput["currency"],
      status: (text("status") || "under_review") as NonNullable<SubmissionInput["status"]>,
      service_level: text("service_level"),
      tracking_out: text("tracking_out"),
      tracking_back: text("tracking_back"),
      submitted_on: text("submitted_on") || null,
      expected_on: text("expected_on") || null,
      completed_on: text("completed_on") || null,
      actual_cost: plainAmount(text("actual_cost")) || null,
      notes: text("notes"),
    });
  };
  const line = (
    name: "service_level" | "tracking_out" | "tracking_back",
    dir: "ltr" | "auto" = "ltr",
  ) => (
    <TextField
      label={t(`submissions.${name}`)}
      name={name}
      defaultValue={submission?.[name]}
      maxLength={80}
      dir={dir}
    />
  );
  const day = (name: "submitted_on" | "expected_on" | "completed_on") => (
    <TextField
      label={t(`submissions.${name}`)}
      name={name}
      type="date"
      defaultValue={submission?.[name] ?? ""}
    />
  );
  return (
    <form onSubmit={submit} className="grid gap-4" autoComplete="off">
      <TextField
        label={t("submissions.name")}
        name="name"
        defaultValue={submission?.name}
        maxLength={120}
        required
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label={t("cards.company")} name="company" defaultValue={submission?.company}>
          {gradingCompanies.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.currency")}
          name="currency"
          defaultValue={submission?.currency ?? defaultCurrency}
        >
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        {submission && (
          <>
            <SelectField
              label={t("submissions.status")}
              name="status"
              defaultValue={submission.status}
            >
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {t(`submissions.status_${status}`)}
                </option>
              ))}
            </SelectField>
            <TextField
              label={t("submissions.actual_cost")}
              hint={t("submissions.actualCostHint")}
              name="actual_cost"
              defaultValue={submission.actual_cost ?? ""}
              inputMode="decimal"
              pattern={AMOUNT}
              dir="ltr"
            />
            {day("submitted_on")}
            {day("expected_on")}
            {day("completed_on")}
            {line("service_level", "auto")}
            {line("tracking_out")}
            {line("tracking_back")}
          </>
        )}
      </div>
      {submission && (
        <TextAreaField
          label={t("submissions.notes")}
          name="notes"
          defaultValue={submission.notes}
          maxLength={4000}
        />
      )}
      <ErrorNotice error={error} />
      <Button type="submit" busy={busy} className="justify-self-start">
        {t(submission ? "common.save" : "submissions.create")}
      </Button>
    </form>
  );
}
