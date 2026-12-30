import { api, unwrap } from "@/lib/api/client";

function formOf(file: File, expected?: number) {
  const form = new FormData();
  form.set("file", file);
  if (expected !== undefined) form.set("expected", String(expected));
  return form;
}

// The generated types describe the file as text. The serializers send the real one.
export const previewResults = (file: File) =>
  unwrap(
    api.POST("/api/v1/submissions/imports/preview", {
      body: { file: "" },
      bodySerializer: () => formOf(file),
    }),
  );

export const importResults = (file: File, expected: number) =>
  unwrap(
    api.POST("/api/v1/submissions/imports", {
      body: { file: "", expected },
      bodySerializer: () => formOf(file, expected),
    }),
  );
