"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { CheckField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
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
    <div className="grid max-w-3xl gap-8">
      <div>
        <h1 className="label-type text-3xl">{t("title")}</h1>
        <p className="mt-2 text-muted">{t("intro")}</p>
        <p className="mt-2 font-semibold">{t("onlyReal")}</p>
      </div>
      {save.data && (
        <p role="status" className="label-type text-xl">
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
              className="inline-flex min-h-11 items-center gap-2 font-semibold text-action hover:underline"
            >
              <Download size={18} aria-hidden="true" />
              {t("template")}
            </a>
            <span className="block text-sm text-muted">{t("templateNote")}</span>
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
        <p className="mb-3 font-semibold break-all">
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
        <section>
          <h2 className="label-type text-xl">{t("saleImports.refused")}</h2>
          <p className="mt-1 mb-3 text-muted">{t("saleImports.refusedNote")}</p>
          <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
            {preview.problem_rows.map(({ line, issues, description }) => (
              <li key={line} className="px-4 py-3">
                <p className="font-semibold">
                  {t("imports.line", { line })}:{" "}
                  {issues.map((issue) => t(`saleIssues.${issue}`)).join(" ")}
                </p>
                <p className="text-sm break-words text-muted">
                  <bdi>{description}</bdi>
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {preview.samples.length > 0 && (
        <section>
          <h2 className="label-type mb-3 text-xl">{t("imports.sample")}</h2>
          <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
            {preview.samples.slice(0, 8).map((sale) => (
              <li key={sale.line} className="flex justify-between gap-4 px-4 py-3">
                <span className="min-w-0 break-words">
                  <bdi className="font-semibold">{sale.name}</bdi>{" "}
                  <bdi className="text-sm">{sale.number}</bdi>
                  <span className="block text-sm text-muted">
                    <bdi>
                      {[sale.set_name, sale.artwork !== "Standard" && sale.artwork, sale.detail]
                        .filter(Boolean)
                        .join(" · ")}
                    </bdi>
                  </span>
                </span>
                <span className="shrink-0 text-end">
                  <bdi className="font-semibold">{money(sale.amount, sale.currency)}</bdi>
                  <span className="block text-sm text-muted">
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
        </section>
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
  if (!past.data?.length) return <ErrorNotice error={past.error} />;
  return (
    <section>
      <h2 className="label-type mb-3 text-xl">{t("history")}</h2>
      <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
        {past.data.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2">
            <span className="min-w-0">
              <bdi className="font-semibold break-all">{item.filename}</bdi>
              <span className="block text-sm text-muted">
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
    </section>
  );
}
