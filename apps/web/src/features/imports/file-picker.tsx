"use client";

import { FileUp } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/cn";

/** Choose or drop one spreadsheet. */
export function FilePicker({ busy, onFile }: { busy: boolean; onFile: (file: File) => void }) {
  const t = useTranslations("imports");
  return (
    <label
      className={cn(
        "grid cursor-pointer place-items-center gap-3 rounded-xl border-2 border-dashed border-control bg-surface px-6 py-12 text-center focus-within:border-action hover:border-action",
        busy && "pointer-events-none opacity-60",
      )}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        const file = event.dataTransfer.files[0];
        if (file) onFile(file);
      }}
    >
      <FileUp size={32} className="text-action" aria-hidden="true" />
      <span className="font-semibold text-lg" role="status">
        {busy ? t("reading") : t("choose")}
      </span>
      <span className="text-sm text-muted">{t("limits")}</span>
      <input
        type="file"
        aria-label={t("choose")}
        accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        className="sr-only"
        disabled={busy}
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
          // Choosing the same file again must count as a change.
          event.target.value = "";
        }}
      />
    </label>
  );
}
