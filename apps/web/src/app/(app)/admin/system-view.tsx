"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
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
      <h1 className="label-type mb-8 text-3xl">{t("title")}</h1>
      {status.isPending && <Skeleton className="h-64" />}
      {status.isError && <ErrorNotice error={status.error} onRetry={() => void status.refetch()} />}
      {status.data && <Status status={status.data} />}
    </>
  );
}

function useTime() {
  const format = useFormatter();
  return (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short" });
}

function Status({ status }: { status: SystemStatus }) {
  const t = useTranslations("system");
  const size = useSize();
  const time = useTime();
  return (
    <>
      <dl className="grid overflow-hidden rounded-xl border border-line bg-surface sm:grid-cols-2">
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
            <span className="text-muted">{t("offsiteOff")}</span>
          )}
        </Row>
        <Row label={t("databaseSize")}>{size(status.database_bytes)}</Row>
        <Row label={t("schema")}>{status.schema_revision}</Row>
      </dl>

      <Sources />
      <Connections />
      <Storage />
      <RunButtons />
      <Plans />

      {status.failed_jobs.length > 0 && (
        <Jobs title={t("failedJobs")} jobs={status.failed_jobs} canRepeat />
      )}
      <Jobs title={t("jobs")} jobs={status.recent_jobs} />
    </>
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
    <section>
      <h2 className="label-type mt-12 mb-4 text-xl">{title}</h2>
      {jobs.length === 0 ? (
        <p className="text-muted">{t("noJobs")}</p>
      ) : (
        <div
          role="region"
          aria-label={title}
          tabIndex={0}
          className="overflow-x-auto rounded-xl border border-line bg-surface"
        >
          <table className="w-full text-start text-sm">
            <thead>
              <tr className="border-b border-line text-muted">
                {(["job", "status", "started", "attempts", "result"] as const).map((column) => (
                  <th key={column} scope="col" className="px-4 py-3 text-start font-semibold">
                    {t(column)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {jobs.map((job) => (
                <tr key={job.id} className="whitespace-nowrap">
                  <td className="px-4 py-3">
                    <bdi>{job.job}</bdi>
                  </td>
                  <td className={`px-4 py-3 ${job.status === "failed" ? "text-danger" : ""}`}>
                    {t(job.status)}
                  </td>
                  <td className="px-4 py-3">{time(job.started_at)}</td>
                  <td className="px-4 py-3">{job.attempts}</td>
                  <td className="px-4 py-3">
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
    </section>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="border-b border-line px-5 py-4 last:border-0">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-1 font-semibold">{children}</dd>
    </div>
  );
}

function Health({ ok, detail }: { ok: boolean; detail?: string }) {
  const t = useTranslations("system");
  const Icon = ok ? CircleCheck : CircleX;
  return (
    <span className="flex flex-wrap items-center gap-x-2">
      <Icon size={18} className={ok ? "text-good" : "text-danger"} aria-hidden="true" />
      {t(ok ? "working" : "failing")}
      {detail && <span className="text-sm font-normal text-muted">{detail}</span>}
    </span>
  );
}
