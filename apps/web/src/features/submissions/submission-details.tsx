"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { setLabel } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { grades } from "@/features/cards/options";
import { useSignedMoney } from "@/features/grading/result";
import {
  api,
  unwrap,
  type ResultInput,
  type SubmissionInput,
  type SubmissionPage,
} from "@/lib/api/client";
import { AddCards } from "./add-cards";
import { submission as one, submissionList, useSubmissionChange } from "./queries";
import { changedResults, NOT_GRADED, toRow, WAITING, type ResultRow } from "./results-form";
import { SubmissionForm } from "./submission-form";
import { Totals } from "./totals";

const path = (id: string) => ({ path: { submission_id: id } });

export function SubmissionDetails({ id }: { id: string }) {
  const t = useTranslations("submissions");
  const router = useRouter();
  const client = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const page = useQuery(one(id));
  const save = useSubmissionChange(id, (body: SubmissionInput) =>
    unwrap(api.PUT("/api/v1/submissions/{submission_id}", { params: path(id), body })),
  );
  const remove = useMutation({
    mutationFn: () =>
      unwrap(api.DELETE("/api/v1/submissions/{submission_id}", { params: path(id) })),
    onSuccess: async () => {
      router.push("/submissions");
      client.removeQueries({ queryKey: one(id).queryKey });
      await client.invalidateQueries({ queryKey: submissionList.queryKey });
    },
  });
  if (page.error) return <ErrorNotice error={page.error} />;
  if (!page.data) return <Skeleton className="h-96 max-w-3xl" />;
  const { submission, items } = page.data;
  const isPlanning = submission.status === "under_review" || submission.status === "ready";
  return (
    <>
      <Link href="/submissions" className="text-sm font-semibold text-action hover:underline">
        {t("back")}
      </Link>
      <div className="mt-2 mb-6">
        <h1 className="label-type text-3xl break-words">
          <bdi>{submission.name}</bdi>
        </h1>
        <p className="text-muted">
          <bdi>{submission.company}</bdi> · {t(`status_${submission.status}`)} ·{" "}
          {t("cards", { count: items.length })}
        </p>
      </div>
      {items.length > 0 && (
        <div className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5">
          <Totals submission={submission} />
          <p className="mt-4 text-sm text-muted">{t(isPlanning ? "liveNote" : "frozenNote")}</p>
        </div>
      )}
      {/* A new key after each save, so that the fields show what is stored. */}
      {items.length > 0 && <Items key={JSON.stringify(items.map(toRow))} page={page.data} />}
      {isPlanning && <AddCards submission={submission} />}
      <section
        aria-labelledby="details-title"
        className="max-w-3xl rounded-xl border border-line bg-surface p-5"
      >
        <h2 id="details-title" className="mb-4 font-semibold">
          {t("details")}
        </h2>
        <SubmissionForm
          key={submission.status}
          submission={submission}
          onSubmit={(value) => save.mutate(value)}
          busy={save.isPending}
          error={save.error}
        />
        <Button
          variant="quiet"
          className="mt-4 -ms-4 text-danger"
          onClick={() => setConfirming(true)}
        >
          {t("remove")}
        </Button>
      </section>
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t("removeQuestion", { name: submission.name })}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => remove.mutate()}
        busy={remove.isPending}
        error={remove.error}
      />
    </>
  );
}

/** The cards. Once they are sent, each one takes the grade that came back. */
function Items({ page: { submission, items } }: { page: SubmissionPage }) {
  const t = useTranslations("submissions");
  const signed = useSignedMoney(submission.currency);
  const [rows, setRows] = useState<Record<string, ResultRow>>(() =>
    Object.fromEntries(items.map((item) => [item.id, toRow(item)])),
  );
  const isPlanning = submission.status === "under_review" || submission.status === "ready";
  const params = path(submission.id);
  const record = useSubmissionChange(submission.id, (results: ResultInput[]) =>
    unwrap(api.PUT("/api/v1/submissions/{submission_id}/results", { params, body: { results } })),
  );
  const drop = useSubmissionChange(submission.id, (item_id: string) =>
    unwrap(
      api.DELETE("/api/v1/submissions/{submission_id}/cards/{item_id}", {
        params: { path: { submission_id: submission.id, item_id } },
      }),
    ),
  );
  const changed = changedResults(items, rows);
  const set = (id: string, part: Partial<ResultRow>) =>
    setRows((current) => {
      const row = current[id];
      return row ? { ...current, [id]: { ...row, ...part } } : current;
    });
  const field = "min-h-11 w-full min-w-0 rounded-md border border-control bg-surface px-2 text-ink";
  return (
    <section
      aria-labelledby="items-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="items-title" className="font-semibold">
        {t("itemsTitle")}
      </h2>
      {!isPlanning && <p className="mt-1 text-sm text-muted">{t("resultsHint")}</p>}
      <ErrorNotice error={record.error ?? drop.error} />
      <ul className="mt-3 divide-y divide-line">
        {items.map((item) => {
          const row = rows[item.id] ?? toRow(item);
          const name = item.card?.card.name ?? t("removedCard");
          return (
            <li key={item.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              {item.card && <CardPicture item={item.card} />}
              <div className="min-w-0 flex-1 basis-52 text-sm">
                {item.card ? (
                  <Link
                    href={`/cards/${item.card.id}`}
                    className="text-base font-semibold break-words hover:underline"
                  >
                    <bdi>{name}</bdi>
                  </Link>
                ) : (
                  <span className="text-base text-muted">{name}</span>
                )}{" "}
                {item.card && (
                  <>
                    <bdi className="text-muted">{item.card.card.number}</bdi>
                    <span className="block break-words text-muted">
                      <bdi>{setLabel(item.card.card)}</bdi>
                    </span>
                  </>
                )}
                <span className="block">
                  {item.expected_gain
                    ? t("expectedGain", { amount: signed(item.expected_gain) ?? "" })
                    : t("noExpectation")}
                  {item.actual_gain && (
                    <span className="font-semibold">
                      {" · "}
                      {t("actualGain", { amount: signed(item.actual_gain) ?? "" })}
                    </span>
                  )}
                </span>
              </div>
              {isPlanning ? (
                <Button
                  variant="quiet"
                  className="size-11 shrink-0 px-0"
                  aria-label={t("dropNamed", { name })}
                  busy={drop.isPending && drop.variables === item.id}
                  onClick={() => drop.mutate(item.id)}
                >
                  <Trash2 size={17} aria-hidden="true" />
                </Button>
              ) : (
                <div className="grid w-full grid-cols-2 gap-2 sm:w-72">
                  <select
                    aria-label={t("gradeOf", { name })}
                    className={field}
                    value={row.choice}
                    onChange={(event) => set(item.id, { choice: event.target.value })}
                  >
                    <option value={WAITING}>{t("waiting")}</option>
                    {grades.map((grade) => (
                      <option key={grade}>{grade}</option>
                    ))}
                    <option value="Authentic">Authentic</option>
                    {item.grade_label && item.grade_label !== "Authentic" && !item.grade && (
                      <option>{item.grade_label}</option>
                    )}
                    <option value={NOT_GRADED}>{t("notGraded")}</option>
                  </select>
                  <input
                    aria-label={t("certificationOf", { name })}
                    placeholder={t("certification")}
                    className={field}
                    value={row.certification}
                    maxLength={40}
                    disabled={row.choice === WAITING || row.choice === NOT_GRADED}
                    onChange={(event) => set(item.id, { certification: event.target.value })}
                    autoComplete="off"
                  />
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {!isPlanning && (
        <Button
          className="mt-4"
          disabled={changed.length === 0}
          busy={record.isPending}
          onClick={() => record.mutate(changed)}
        >
          {t("saveResults")}
        </Button>
      )}
    </section>
  );
}
