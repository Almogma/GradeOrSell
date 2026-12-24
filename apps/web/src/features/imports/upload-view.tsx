"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap } from "@/lib/api/client";
import { cn } from "@/lib/cn";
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
      <label
        className={cn(
          "grid cursor-pointer place-items-center gap-3 rounded-xl border-2 border-dashed border-control bg-surface px-6 py-12 text-center focus-within:border-action hover:border-action",
          upload.isPending && "pointer-events-none opacity-60",
        )}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          const file = event.dataTransfer.files[0];
          if (file) upload.mutate(file);
        }}
      >
        <FileUp size={32} className="text-action" aria-hidden="true" />
        <span className="label-type text-lg" role="status">
          {upload.isPending ? t("reading") : t("choose")}
        </span>
        <span className="text-sm text-muted">{t("limits")}</span>
        <input
          type="file"
          aria-label={t("choose")}
          accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          className="sr-only"
          disabled={upload.isPending}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) upload.mutate(file);
            // Choosing the same file again must count as a change.
            event.target.value = "";
          }}
        />
      </label>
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
