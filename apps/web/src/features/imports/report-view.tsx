"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Crumbs } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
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
    <div className="grid gap-4">
      <div role="status">
        <Crumbs items={[{ href: "/import", label: t("title") }]} />
        <h1 className="text-3xl font-semibold">
          {job.status === "undone"
            ? t("undone")
            : report.changed === 0
              ? t("done", { count: report.added })
              : t("doneChanges", { added: report.added, changed: report.changed })}
        </h1>
        <p className="mt-1 text-sm text-muted">
          <bdi className="break-all">{job.filename}</bdi>
          {job.committed_at &&
            ` · ${format.dateTime(new Date(job.committed_at), { dateStyle: "medium", timeStyle: "short" })}`}
        </p>
        {job.status === "undone" && (
          <p className="mt-2 text-sm">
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
    <Panel title={t("imports.notImported")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {rows.data?.map(({ line, issues, cells }) => (
          <li key={line} className="px-4 py-2">
            <p className="text-sm font-medium">
              {t("imports.line", { line })}:{" "}
              {issues.map((issue) => t(`issues.${issue}`)).join(". ")}
            </p>
            <p className="text-xs wrap-anywhere text-muted">
              <bdi>{cells.filter(Boolean).join(" · ")}</bdi>
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
