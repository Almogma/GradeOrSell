"use client";

import { TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { errorKey } from "@/lib/api/error";
import { Button } from "./button";

export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const t = useTranslations();
  if (!error) return null;
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-md border border-danger/60 bg-danger-soft px-3 py-2.5 text-sm"
    >
      <TriangleAlert size={18} className="shrink-0 text-danger" aria-hidden="true" />
      <p className="flex-1">{t(`errors.${errorKey(error)}`)}</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      )}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-line/60 ${className ?? ""}`} />;
}
