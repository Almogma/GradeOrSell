"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Download } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ErrorNotice } from "@/components/ui/notice";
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
    <div className="grid max-w-2xl gap-8">
      <div>
        <h1 className="label-type text-3xl">{t("title")}</h1>
        <p className="mt-2 text-muted">{t("intro")}</p>
      </div>
      <ErrorNotice error={upload.error} />
      <FilePicker busy={upload.isPending} onFile={(file) => upload.mutate(file)} />
      <section className="rounded-xl border border-line bg-surface p-5">
        <h2 className="label-type text-xl">{t("fillIn")}</h2>
        <p className="mt-1 text-muted">{t("fillInBody")}</p>
        <a
          href="/api/v1/cards/export"
          download
          className="mt-3 inline-flex min-h-11 items-center gap-2 font-semibold text-action hover:underline"
        >
          <Download size={18} aria-hidden="true" />
          {t("fillInDownload")}
        </a>
      </section>
      <p>
        <Link href="/import/sales" className="font-semibold text-action hover:underline">
          {t("salesInstead")}
        </Link>
      </p>
      <History />
    </div>
  );
}

function History() {
  const t = useTranslations("imports");
  const format = useFormatter();
  const imports = useQuery(importList);
  if (!imports.data?.length) return <ErrorNotice error={imports.error} />;
  return (
    <section>
      <h2 className="label-type mb-3 text-xl">{t("history")}</h2>
      <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
        {imports.data.map((job) => (
          <li key={job.id}>
            <Link
              href={`/import/${job.id}`}
              className="flex flex-wrap justify-between gap-x-4 px-4 py-3 hover:bg-raised"
            >
              <bdi className="font-semibold break-all">{job.filename}</bdi>
              <span className="text-sm text-muted">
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
    </section>
  );
}
