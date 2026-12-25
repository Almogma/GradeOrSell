import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";

export const saleImportList = queryOptions({
  queryKey: ["sale-imports"],
  queryFn: () => unwrap(api.GET("/api/v1/sales/imports")),
});

export type Upload = { file: File; areAllSales: boolean };

function formOf({ file, areAllSales }: Upload, expected?: number) {
  const form = new FormData();
  form.set("file", file);
  form.set("are_all_sales", String(areAllSales));
  if (expected !== undefined) form.set("expected", String(expected));
  return form;
}

// The generated types describe the file as text. The serializers send the real one.
export const previewSales = (upload: Upload) =>
  unwrap(
    api.POST("/api/v1/sales/imports/preview", {
      body: { file: "", are_all_sales: upload.areAllSales },
      bodySerializer: () => formOf(upload),
    }),
  );

export const importSales = (upload: Upload, expected: number) =>
  unwrap(
    api.POST("/api/v1/sales/imports", {
      body: { file: "", are_all_sales: upload.areAllSales, expected },
      bodySerializer: () => formOf(upload, expected),
    }),
  );
