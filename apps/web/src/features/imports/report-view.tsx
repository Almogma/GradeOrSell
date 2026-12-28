"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { api, unwrap, type ImportJob } from "@/lib/api/client";
import { Numbers } from "./numbers";
import { importJob, skippedRows } from "./queries";

/** What a finished import did, and the way back. */
export function ReportView({ job }: { job: ImportJob }) {
  const t = useTranslations("imports");
  const format = useFormatter();
  const client = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const undo = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/api/v1/imports/{job_id}/undo", { params: { path: { job_id: job.id } } })),
    onSuccess: async (saved) => {
      client.setQueryData(importJob(job.id).queryKey, saved);
      setConfirming(false);
      await client.invalidateQueries();
    },
  });
  const { report } = job;
  if (!report) return null;
  return (
    <div className="grid gap-8">
      <div role="status">
        <h1 className="label-type text-3xl">
          {job.status === "undone"
            ? t("undone")
            : report.changed === 0
              ? t("done", { count: report.added })
              : t("doneChanges", { added: report.added, changed: report.changed })}
        </h1>
        <p className="mt-2 text-muted">
          <bdi className="break-all">{job.filename}</bdi>
          {job.committed_at &&
            ` · ${format.dateTime(new Date(job.committed_at), { dateStyle: "medium", timeStyle: "short" })}`}
        </p>
        {job.status === "undone" && (
          <p className="mt-2">
            {t(report.restored == null ? "undoneBody" : "restoredBody", {
              restored: format.number(report.restored ?? 0),
              removed: format.number(report.removed ?? 0),
              kept: format.number(report.kept ?? 0),
            })}
          </p>
        )}
      </div>
      {job.status === "committed" && (
        <>
          <Numbers
            figures={[
              { label: t("added"), value: report.added, strong: true },
              { label: t("have"), value: report.present },
              report.changed > 0
                ? { label: t("changed"), value: report.changed, strong: true }
                : { label: t("countedOnce"), value: report.in_other_list },
              { label: t("notImported"), value: report.rows.problem ?? 0 },
            ]}
          />
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/cards">{t("viewCards")}</ButtonLink>
            <Button variant="quiet" onClick={() => setConfirming(true)}>
              {t("undo")}
            </Button>
          </div>
          {(report.rows.problem ?? 0) > 0 && <SkippedRows job={job} />}
        </>
      )}
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t(report.changed > 0 ? "undoChangesQuestion" : "undoQuestion")}
        body={t(report.changed > 0 ? "undoChangesBody" : "undoBody")}
        action={t("undo")}
        onConfirm={() => undo.mutate()}
        busy={undo.isPending}
        error={undo.error}
      />
    </div>
  );
}

function SkippedRows({ job }: { job: ImportJob }) {
  const t = useTranslations();
  const rows = useQuery(skippedRows(job.id));
  return (
    <section>
      <h2 className="label-type mb-3 text-xl">{t("imports.notImported")}</h2>
      <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
        {rows.data?.map(({ line, issues, cells }) => (
          <li key={line} className="px-4 py-3">
            <p className="font-semibold">
              {t("imports.line", { line })}:{" "}
              {issues.map((issue) => t(`issues.${issue}`)).join(". ")}
            </p>
            <p className="text-sm break-words text-muted">
              <bdi>{cells.filter(Boolean).join(" · ")}</bdi>
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
