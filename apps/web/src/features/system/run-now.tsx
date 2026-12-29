"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Runnable = components["schemas"]["RunInput"]["job"];

const offered = [
  ["pricing.sync", "run_pricing_sync"],
  ["pricing.history", "run_pricing_history"],
  ["pricing.match", "run_pricing_match"],
  ["currencies.sync", "run_currencies_sync"],
  ["notifications.check", "run_notifications_check"],
] as const satisfies readonly (readonly [Runnable, string])[];

const runnable: ReadonlySet<string> = new Set<Runnable>([
  ...offered.map(([job]) => job),
  "identity.purge_expired_sessions",
  "inspection.remove_unclaimed_photos",
]);

/** Backups run in a program of their own, which tries again by itself. */
export function isRunnable(job: string): job is Runnable {
  return runnable.has(job);
}

export function useRun() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (job: Runnable) => unwrap(api.POST("/api/v1/admin/jobs", { body: { job } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["system"] }),
  });
}

export function RunButtons() {
  const t = useTranslations("system");
  const run = useRun();
  return (
    <Panel title={t("runNow")} note={t("runNowNote")}>
      <div className="flex flex-wrap gap-2">
        {offered.map(([job, label]) => (
          <Button
            key={job}
            variant="secondary"
            busy={run.isPending && run.variables === job}
            onClick={() => run.mutate(job)}
          >
            {t(label)}
          </Button>
        ))}
      </div>
      <p role="status" className="mt-2 text-sm empty:hidden">
        {run.isSuccess && t("runStarted")}
      </p>
      <ErrorNotice error={run.error} />
    </Panel>
  );
}
