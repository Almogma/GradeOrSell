"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Status } from "@/components/ui/status";
import { Plans } from "@/features/plans/plans";
import { Connections } from "@/features/system/connections";
import { useSize } from "@/features/system/size";
import { Sources } from "@/features/system/sources";
import { Storage } from "@/features/system/storage";
import { isRunnable, RunButtons, useRun } from "@/features/system/run-now";
import { api, unwrap, type SystemStatus } from "@/lib/api/client";

export function SystemView() {
  const t = useTranslations("system");
  const status = useQuery({
    queryKey: ["system"],
    queryFn: () => unwrap(api.GET("/api/v1/admin/system")),
    refetchInterval: 30_000,
  });
  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} />
      {status.isPending && <Skeleton className="h-64" />}
      {status.isError && <ErrorNotice error={status.error} onRetry={() => void status.refetch()} />}
      {status.data && <Overall status={status.data} />}
    </>
  );
}

function useTime() {
  const format = useFormatter();
  return (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short" });
}

function Overall({ status }: { status: SystemStatus }) {
  const t = useTranslations("system");
  const size = useSize();
  const time = useTime();
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
      <dl className="grid grid-cols-2 overflow-hidden rounded-xl border border-line bg-surface *:-ms-px *:-mt-px *:border-s *:border-t *:border-line sm:grid-cols-3 xl:grid-cols-6">
        <Row label={t("database")}>
          <Health ok={status.database_ready} />
        </Row>
        <Row label={t("redis")}>
          <Health ok={status.redis_ready} />
        </Row>
        <Row label={t("worker")}>
          <Health
            ok={status.worker_last_seen !== null}
            detail={
              status.worker_last_seen
                ? t("workerSeen", { time: time(status.worker_last_seen) })
                : t("workerMissing")
            }
          />
        </Row>
        <Row label={t("backup")}>
          <Health
            ok={status.backup_is_recent}
            detail={
              status.last_backup
                ? t("backupMade", { time: time(status.last_backup) })
                : t("backupMissing")
            }
          />
        </Row>
        <Row label={t("offsite")}>
          {status.offsite ? (
            <Health
              ok={status.offsite.is_recent}
              detail={
                status.offsite.last
                  ? t("backupMade", { time: time(status.offsite.last) })
                  : t("backupMissing")
              }
            />
          ) : (
            <Status state="off">{t("offsiteOff")}</Status>
          )}
        </Row>
        <Row label={t("databaseSize")}>
          {size(status.database_bytes)}
          <span className="block text-xs font-normal text-muted">
            {t("schemaIs", { version: status.schema_revision ?? "?" })}
          </span>
        </Row>
      </dl>

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-2">
        <Sources />
        <div className="grid gap-4">
          <Connections />
          <RunButtons />
          <Storage />
        </div>
      </div>
      <Plans />

      {status.failed_jobs.length > 0 && (
        <Jobs title={t("failedJobs")} jobs={status.failed_jobs} canRepeat />
      )}
      <Jobs title={t("jobs")} jobs={status.recent_jobs} />
    </div>
  );
}

function Jobs({
  title,
  jobs,
  canRepeat = false,
}: {
  title: string;
  jobs: SystemStatus["recent_jobs"];
  canRepeat?: boolean;
}) {
  const t = useTranslations("system");
  const run = useRun();
  const time = useTime();
  return (
    <Panel title={title} flush>
      {jobs.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("noJobs")}</p>
      ) : (
        <div
          role="group"
          aria-label={title}
          tabIndex={0}
          className="overflow-x-auto border-t border-line"
        >
          <table className="w-full text-start text-sm">
            <thead>
              <tr className="border-b border-line bg-raised/50 text-xs text-muted">
                {(["job", "status", "started", "attempts", "result"] as const).map((column) => (
                  <th key={column} scope="col" className="px-4 py-2 text-start font-medium">
                    {t(column)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {jobs.map((job) => (
                <tr key={job.id} className="whitespace-nowrap">
                  <td className="px-4 py-2">
                    <bdi>{job.job}</bdi>
                  </td>
                  <td className={`px-4 py-2 ${job.status === "failed" ? "text-danger" : ""}`}>
                    {t(job.status)}
                  </td>
                  <td className="px-4 py-2">{time(job.started_at)}</td>
                  <td className="px-4 py-2">{job.attempts}</td>
                  <td className="px-4 py-2">
                    <bdi>{job.summary}</bdi>
                    {canRepeat && isRunnable(job.job) && (
                      <Button
                        variant="quiet"
                        className="ms-2"
                        busy={run.isPending}
                        onClick={() => isRunnable(job.job) && run.mutate(job.job)}
                      >
                        {t("runAgain")}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 px-4 py-3">
      <dt className="caption">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

function Health({ ok, detail }: { ok: boolean; detail?: string }) {
  const t = useTranslations("system");
  return (
    <>
      <Status state={ok ? "good" : "bad"}>{t(ok ? "working" : "failing")}</Status>
      {detail && <span className="block text-xs font-normal text-muted">{detail}</span>}
    </>
  );
}
