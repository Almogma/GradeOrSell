"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Delta } from "@/components/ui/delta";
import { ErrorNotice, LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useToast } from "@/components/ui/toast";
import { setLabel } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { grades } from "@/features/cards/options";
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
import { Steps } from "./steps";
import { SubmissionForm } from "./submission-form";
import { Totals } from "./totals";

const path = (id: string) => ({ path: { submission_id: id } });

export function SubmissionDetails({ id }: { id: string }) {
  const t = useTranslations("submissions");
  const router = useRouter();
  const client = useQueryClient();
  const toast = useToast();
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
  if (page.error)
    return (
      <>
        <PageHeader
          crumbs={[{ href: "/submissions", label: t("title") }]}
          title={t("submission")}
        />
        <LoadError error={page.error} />
      </>
    );
  if (!page.data) return <Skeleton className="h-96" />;
  const { submission, items } = page.data;
  const isPlanning = submission.status === "under_review" || submission.status === "ready";
  return (
    <>
      <PageHeader
        title={<bdi>{submission.name}</bdi>}
        intro={
          <>
            <bdi>{submission.company}</bdi> · {t("cards", { count: items.length })}
            {submission.is_imported && <> · {t("imported")}</>}
          </>
        }
        crumbs={[{ href: "/submissions", label: t("title") }]}
        actions={
          <Button variant="danger" onClick={() => setConfirming(true)}>
            <Trash2 size={15} aria-hidden="true" />
            {t("remove")}
          </Button>
        }
      />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
        {!submission.is_imported && <Steps status={submission.status} />}
        {items.length > 0 && <Totals submission={submission} />}
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,1fr)_24rem]">
          <div className="grid gap-4">
            {/* A new key after each save, so that the fields show what is stored. */}
            {items.length > 0 && <Items key={JSON.stringify(items.map(toRow))} page={page.data} />}
            {isPlanning && <AddCards submission={submission} />}
          </div>
          <Panel title={t("details")}>
            <SubmissionForm
              key={submission.status}
              submission={submission}
              onSubmit={(value) => save.mutate(value, { onSuccess: () => toast(t("saved")) })}
              busy={save.isPending}
              error={save.error}
            />
          </Panel>
        </div>
      </div>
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
  const toast = useToast();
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
  const field =
    "min-h-control w-full min-w-0 rounded-md border border-control/70 bg-surface px-2 text-sm text-ink";
  return (
    <Panel
      title={t("itemsTitle")}
      {...(!isPlanning && { note: t(submission.is_imported ? "importedHint" : "resultsHint") })}
      actions={
        !isPlanning &&
        !submission.is_imported && (
          <Button
            disabled={changed.length === 0}
            busy={record.isPending}
            onClick={() => record.mutate(changed, { onSuccess: () => toast(t("resultsSaved")) })}
          >
            {t("saveResults")}
          </Button>
        )
      }
    >
      <ErrorNotice error={record.error ?? drop.error} />
      <ul className="divide-y divide-line">
        {items.map((item) => {
          const row = rows[item.id] ?? toRow(item);
          const { name } = item;
          return (
            <li
              key={item.id}
              className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2 first:pt-0 last:pb-0"
            >
              {item.card && <CardPicture item={item.card} />}
              <div className="min-w-0 flex-1 basis-52 text-sm">
                {item.card ? (
                  <Link
                    href={`/cards/${item.card.id}`}
                    className="text-base font-medium wrap-anywhere hover:underline"
                  >
                    <bdi>{name}</bdi>
                  </Link>
                ) : (
                  <bdi className="text-base wrap-anywhere">{name}</bdi>
                )}{" "}
                <bdi className="text-muted">{item.number}</bdi>
                <span className="block text-xs wrap-anywhere text-muted">
                  {item.card ? (
                    <bdi>{setLabel(item.card.card)}</bdi>
                  ) : (
                    t(submission.is_imported ? "notInCollection" : "removedCard")
                  )}
                </span>
                <span className="flex flex-wrap gap-x-3 text-xs text-muted">
                  {item.expected_gain ? (
                    <span>
                      {t("expected")}{" "}
                      <Delta
                        amount={Number(item.expected_gain)}
                        currency={submission.currency}
                        className="text-xs"
                      />
                    </span>
                  ) : (
                    !submission.is_imported && t("noExpectation")
                  )}
                  {item.actual_gain && (
                    <span>
                      {t("actual")}{" "}
                      <Delta
                        amount={Number(item.actual_gain)}
                        currency={submission.currency}
                        className="text-xs"
                      />
                    </span>
                  )}
                </span>
              </div>
              {submission.is_imported ? (
                <p className="text-end text-sm">
                  <bdi className="font-semibold">
                    {[item.grade, item.grade_label].filter(Boolean).join(" ")}
                  </bdi>
                  <bdi className="block text-xs text-muted">{item.certification_number}</bdi>
                </p>
              ) : isPlanning ? (
                <Button
                  variant="quiet"
                  size="icon"
                  aria-label={t("dropNamed", { name })}
                  busy={drop.isPending && drop.variables === item.id}
                  onClick={() => drop.mutate(item.id)}
                >
                  <Trash2 size={16} aria-hidden="true" />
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
    </Panel>
  );
}
