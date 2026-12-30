"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { FilePicker } from "@/features/imports/file-picker";
import { Numbers } from "@/features/imports/numbers";
import { ProblemList } from "@/features/imports/problem-list";
import type { components } from "@/lib/api/schema";
import { importResults, previewResults } from "./queries";

type Preview = components["schemas"]["ResultsPreview"];

const SAMPLES = 8;

/** Record the grades of past PSA submissions from a file, after showing what that would do. */
export function ResultImportView() {
  const t = useTranslations("resultImports");
  const router = useRouter();
  const client = useQueryClient();
  const [reviewed, setReviewed] = useState<{ file: File; preview: Preview }>();
  const read = useMutation({
    mutationFn: previewResults,
    onSuccess: (preview, file) => setReviewed({ file, preview }),
  });
  const save = useMutation({
    mutationFn: ({ file, preview }: { file: File; preview: Preview }) =>
      importResults(file, preview.added),
    onSuccess: async ({ submission_id }) => {
      router.push(`/submissions/${submission_id}`);
      // They also change the chance of a 10 on other pages.
      await client.invalidateQueries();
    },
  });
  return (
    <div className="grid max-w-4xl grid-cols-[minmax(0,1fr)] gap-4">
      <PageHeader
        crumbs={[{ href: "/submissions", label: t("back") }]}
        title={t("title")}
        intro={t("intro")}
      />
      <ErrorNotice error={read.error ?? save.error} />
      {reviewed ? (
        <>
          <Review preview={reviewed.preview} filename={reviewed.file.name} />
          <div className="flex flex-wrap gap-3">
            <Button
              disabled={reviewed.preview.added === 0}
              busy={save.isPending}
              onClick={() => save.mutate(reviewed)}
            >
              {t("save", { count: reviewed.preview.added })}
            </Button>
            <Button
              variant="quiet"
              onClick={() => {
                save.reset();
                setReviewed(undefined);
              }}
            >
              {t("otherFile")}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className="text-sm">{t("columns")}</p>
          <p>
            <a
              href="/api/v1/submissions/imports/template"
              download
              className="inline-flex min-h-control items-center gap-2 text-sm font-medium text-action hover:underline"
            >
              <Download size={16} aria-hidden="true" />
              {t("template")}
            </a>
            <span className="block text-xs text-muted">{t("templateNote")}</span>
          </p>
          <FilePicker busy={read.isPending} onFile={(file) => read.mutate(file)} />
        </>
      )}
    </div>
  );
}

function Review({ preview, filename }: { preview: Preview; filename: string }) {
  const t = useTranslations("resultImports");
  const imports = useTranslations("imports");
  const issues = useTranslations("resultIssues");
  return (
    <>
      <div aria-live="polite">
        <p className="mb-3 text-sm font-medium break-all">
          <bdi>{filename}</bdi>
        </p>
        <Numbers
          figures={[
            { label: imports("willAdd"), value: preview.added, strong: true },
            { label: t("tens"), value: preview.tens },
            { label: t("present"), value: preview.present },
            { label: t("refused"), value: preview.problems },
          ]}
        />
      </div>
      <ProblemList
        title={t("refused")}
        note={t("refusedNote")}
        problems={preview.problem_rows.map(({ line, issues: found, description }) => ({
          line,
          reasons: found.map((issue) => issues(issue)),
          description,
        }))}
      />
      {preview.samples.length > 0 && (
        <Panel title={imports("sample")} flush>
          <ul className="divide-y divide-line border-t border-line">
            {preview.samples.slice(0, SAMPLES).map((item) => (
              <li key={item.line} className="flex justify-between gap-4 px-4 py-2 text-sm">
                <span className="min-w-0 wrap-anywhere">
                  <bdi className="font-medium">{item.name}</bdi> <bdi>{item.number}</bdi>
                  <span className="block text-xs text-muted">
                    <bdi>
                      {[item.set_name, item.artwork !== "Standard" && item.artwork, item.detail]
                        .filter(Boolean)
                        .join(" · ")}
                    </bdi>
                  </span>
                </span>
                <span className="shrink-0 text-end">
                  <bdi className="font-medium">
                    {["PSA", item.grade, item.grade_label].filter(Boolean).join(" ")}
                  </bdi>
                  <bdi className="block text-xs text-muted">{item.certification_number}</bdi>
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  );
}
