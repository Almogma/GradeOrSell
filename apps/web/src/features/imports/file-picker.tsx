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
        "grid cursor-pointer place-items-center gap-2 rounded-xl border border-dashed border-control bg-surface px-6 py-10 text-center focus-within:border-action transition-colors hover:border-action hover:bg-raised/50",
        busy && "pointer-events-none opacity-60",
      )}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        const file = event.dataTransfer.files[0];
        if (file) onFile(file);
      }}
    >
      <span className="grid size-10 place-items-center rounded-lg bg-action-soft text-action">
        <FileUp size={20} aria-hidden="true" />
      </span>
      <span className="text-base font-medium" role="status">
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
