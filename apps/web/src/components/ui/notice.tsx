"use client";

import { useQueryClient } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { ApiError, errorKey } from "@/lib/api/error";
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

/**
 * For data that could not be read. One click asks again for everything on the page that failed,
 * because most of it fails together, such as while the server restarts.
 */
export function LoadError({ error }: { error: unknown }) {
  const client = useQueryClient();
  const isGone = error instanceof ApiError && error.status === 404;
  const askAgain = () =>
    void client.refetchQueries({
      type: "active",
      predicate: ({ state }) => state.status === "error",
    });
  return <ErrorNotice error={error} onRetry={isGone ? undefined : askAgain} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-line/60 ${className ?? ""}`} />;
}
