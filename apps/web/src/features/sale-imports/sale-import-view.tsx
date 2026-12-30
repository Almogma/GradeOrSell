"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { CheckField } from "@/components/ui/field";
import { ErrorNotice, LoadError } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import { FilePicker } from "@/features/imports/file-picker";
import { Numbers } from "@/features/imports/numbers";
import { api, unwrap, type PastSaleImport, type SalesPreview } from "@/lib/api/client";
import { importSales, previewSales, saleImportList, type Upload } from "./queries";

/** Record many completed sales from a file, after showing what that would do. */
export function SaleImportView() {
  const t = useTranslations("saleImports");
  const client = useQueryClient();
  // The last answer stays on the page while the file is read again with another choice.
  const [reviewed, setReviewed] = useState<{ upload: Upload; preview: SalesPreview }>();
  const [areAllSales, setAreAllSales] = useState(false);
  const read = useMutation({
    mutationFn: previewSales,
    onSuccess: (preview, upload) => setReviewed({ upload, preview }),
    onError: () => setAreAllSales(reviewed?.upload.areAllSales ?? false),
  });
  const save = useMutation({
    mutationFn: ({ upload, preview }: { upload: Upload; preview: SalesPreview }) =>
      importSales(upload, preview.added),
    onSuccess: async () => {
      setReviewed(undefined);
      // Sales stand in for graded values, so advice and simulations are out of date too.
      await client.invalidateQueries();
    },
  });
  const check = (upload: Upload) => {
    save.reset();
    setAreAllSales(upload.areAllSales);
    read.mutate(upload);
  };

  return (
    <div className="grid max-w-4xl grid-cols-[minmax(0,1fr)] gap-4">
      <PageHeader
        crumbs={[{ href: "/import", label: t("back") }]}
        title={t("title")}
        intro={
          <>
            {t("intro")} <strong className="font-medium text-ink">{t("onlyReal")}</strong>
          </>
        }
      />
      {save.data && (
        <p role="status" className="font-semibold text-lg">
          {t("done", { count: save.data.added })}
        </p>
      )}
      <ErrorNotice error={read.error ?? save.error} />
      {reviewed ? (
        <>
          <Review
            preview={reviewed.preview}
            filename={reviewed.upload.file.name}
            areAllSales={areAllSales}
            onConfirmSales={(confirmed) => check({ ...reviewed.upload, areAllSales: confirmed })}
          />
          <div className="flex flex-wrap gap-3">
            <Button
              disabled={reviewed.preview.added === 0 || read.isPending}
              busy={save.isPending}
              onClick={() => save.mutate(reviewed)}
            >
              {t("save", { count: reviewed.preview.added })}
            </Button>
            <Button variant="quiet" onClick={() => setReviewed(undefined)}>
              {t("otherFile")}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p>
            <a
              href="/api/v1/sales/imports/template"
              download
              className="inline-flex min-h-control items-center gap-2 text-sm font-medium text-action hover:underline"
            >
              <Download size={16} aria-hidden="true" />
              {t("template")}
            </a>
            <span className="block text-xs text-muted">{t("templateNote")}</span>
          </p>
          <FilePicker
            busy={read.isPending}
            onFile={(file) => check({ file, areAllSales: false })}
          />
          <History />
        </>
      )}
    </div>
  );
}

function Review({
  preview,
  filename,
  areAllSales,
  onConfirmSales,
}: {
  preview: SalesPreview;
  filename: string;
  areAllSales: boolean;
  onConfirmSales: (areAllSales: boolean) => void;
}) {
  const t = useTranslations();
  const format = useFormatter();
  const money = useMoney();
  return (
    <>
      <div aria-live="polite">
        <p className="mb-3 text-sm font-medium break-all">
          <bdi>{filename}</bdi>
        </p>
        <Numbers
          figures={[
            { label: t("imports.willAdd"), value: preview.added, strong: true },
            { label: t("saleImports.present"), value: preview.present },
            { label: t("saleImports.empty"), value: preview.empty },
            { label: t("saleImports.refused"), value: preview.problems },
          ]}
        />
      </div>
      {(preview.unconfirmed > 0 || areAllSales) && (
        <CheckField
          label={t("saleImports.confirmSales")}
          hint={t("saleImports.confirmSalesHint")}
          checked={areAllSales}
          onChange={(event) => onConfirmSales(event.target.checked)}
        />
      )}
      {preview.problem_rows.length > 0 && (
        <Panel title={t("saleImports.refused")} note={t("saleImports.refusedNote")} flush>
          <ul className="divide-y divide-line border-t border-line">
            {preview.problem_rows.map(({ line, issues, description }) => (
              <li key={line} className="px-4 py-2">
                <p className="text-sm font-medium">
                  {t("imports.line", { line })}:{" "}
                  {issues.map((issue) => t(`saleIssues.${issue}`)).join(" ")}
                </p>
                <p className="text-sm wrap-anywhere text-muted">
                  <bdi>{description}</bdi>
                </p>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      {preview.samples.length > 0 && (
        <Panel title={t("imports.sample")} flush>
          <ul className="divide-y divide-line border-t border-line">
            {preview.samples.slice(0, 8).map((sale) => (
              <li key={sale.line} className="flex justify-between gap-4 px-4 py-2 text-sm">
                <span className="min-w-0 wrap-anywhere">
                  <bdi className="font-medium">{sale.name}</bdi>{" "}
                  <bdi className="text-sm">{sale.number}</bdi>
                  <span className="block text-xs text-muted">
                    <bdi>
                      {[sale.set_name, sale.artwork !== "Standard" && sale.artwork, sale.detail]
                        .filter(Boolean)
                        .join(" · ")}
                    </bdi>
                  </span>
                </span>
                <span className="shrink-0 text-end">
                  <bdi className="font-medium">{money(sale.amount, sale.currency)}</bdi>
                  <span className="block text-xs text-muted">
                    {!sale.is_sealed && (
                      <>
                        <bdi>
                          {sale.grading_company ? `${sale.grading_company} ${sale.grade}` : "RAW"}
                        </bdi>
                        {" · "}
                      </>
                    )}
                    {format.dateTime(new Date(sale.sold_on), {
                      dateStyle: "medium",
                      timeZone: "UTC",
                    })}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  );
}

function History() {
  const t = useTranslations("saleImports");
  const format = useFormatter();
  const client = useQueryClient();
  const past = useQuery(saleImportList);
  const [undoing, setUndoing] = useState<PastSaleImport>();
  const undo = useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.DELETE("/api/v1/sales/imports/{import_id}", { params: { path: { import_id: id } } }),
      ),
    onSuccess: async () => {
      setUndoing(undefined);
      await client.invalidateQueries();
    },
  });
  if (!past.data?.length) return <LoadError error={past.error} />;
  return (
    <Panel title={t("history")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {past.data.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2">
            <span className="min-w-0">
              <bdi className="text-sm font-medium break-all">{item.filename}</bdi>
              <span className="block text-xs text-muted">
                {t("recorded", { count: item.remaining })} ·{" "}
                {format.dateTime(new Date(item.created_at), {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </span>
            </span>
            <Button variant="quiet" onClick={() => setUndoing(item)}>
              {t("undo")}
            </Button>
          </li>
        ))}
      </ul>
      <Confirm
        open={undoing !== undefined}
        onClose={() => setUndoing(undefined)}
        title={t("undoQuestion", { count: undoing?.remaining ?? 0 })}
        body={t("undoBody")}
        action={t("undo")}
        onConfirm={() => undoing && undo.mutate(undoing.id)}
        busy={undo.isPending}
        error={undo.error}
      />
    </Panel>
  );
}
