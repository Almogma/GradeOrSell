"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Download } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ErrorNotice, LoadError } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { api, unwrap } from "@/lib/api/client";
import { FilePicker } from "./file-picker";
import { importList, importReview, importsKey } from "./queries";

export function UploadView() {
  const t = useTranslations("imports");
  const router = useRouter();
  const client = useQueryClient();
  const upload = useMutation({
    mutationFn: (file: File) =>
      unwrap(
        api.POST("/api/v1/imports", {
          // The generated type describes the file as text. The serializer sends the real one.
          body: { file: "" },
          bodySerializer: () => {
            const form = new FormData();
            form.set("file", file);
            return form;
          },
        }),
      ),
    onSuccess: async (review) => {
      await client.invalidateQueries({ queryKey: importsKey });
      client.setQueryData(importReview(review.job.id).queryKey, review);
      router.push(`/import/${review.job.id}`);
    },
  });

  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          <ErrorNotice error={upload.error} />
          <FilePicker busy={upload.isPending} onFile={(file) => upload.mutate(file)} />
          <History />
        </div>
        <div className="grid gap-4">
          <Panel title={t("fillIn")}>
            <p className="text-sm text-muted">{t("fillInBody")}</p>
            <a
              href="/api/v1/cards/export"
              download
              className="mt-3 inline-flex min-h-control items-center gap-2 text-sm font-medium text-action hover:underline"
            >
              <Download size={16} aria-hidden="true" />
              {t("fillInDownload")}
            </a>
          </Panel>
          <Panel title={t("salesTitle")}>
            <p className="text-sm text-muted">{t("salesBody")}</p>
            <Link
              href="/import/sales"
              className="mt-3 inline-flex min-h-control items-center text-sm font-medium text-action hover:underline"
            >
              {t("salesInstead")}
            </Link>
          </Panel>
        </div>
      </div>
    </>
  );
}

function History() {
  const t = useTranslations("imports");
  const format = useFormatter();
  const imports = useQuery(importList);
  if (!imports.data?.length) return <LoadError error={imports.error} />;
  return (
    <Panel title={t("history")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {imports.data.map((job) => (
          <li key={job.id}>
            <Link
              href={`/import/${job.id}`}
              className="flex flex-wrap justify-between gap-x-4 px-4 py-2.5 hover:bg-raised"
            >
              <bdi className="text-sm font-medium break-all">{job.filename}</bdi>
              <span className="text-xs text-muted">
                {job.status === "committed" && Boolean(job.report?.rows.problem) && (
                  <span className="text-danger">
                    {t("notImportedCount", { count: job.report?.rows.problem ?? 0 })} ·{" "}
                  </span>
                )}
                {t(job.status)} ·{" "}
                {format.dateTime(new Date(job.created_at), {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
