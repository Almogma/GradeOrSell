"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import type { GradedSales } from "@/lib/api/client";
import { gradedSales } from "./queries";

/** That sales are collected by themselves. Nothing here has to be done. */
export function ProgressNote() {
  const t = useTranslations("gradedSales");
  const found = useQuery(gradedSales(0));
  if (!found.data?.is_on) return null;
  const { progress, source } = found.data;
  return (
    <section
      aria-label={t("title")}
      className="mb-6 flex max-w-3xl flex-wrap items-center gap-4 rounded-xl border border-line bg-surface p-5"
    >
      <div className="min-w-0 flex-1 basis-64">
        <p className="font-semibold">
          {t.rich("collects", {
            source: () => (
              <a
                href="https://assetra.co"
                target="_blank"
                rel="noreferrer"
                className="text-action underline"
              >
                <bdi>{source}</bdi>
              </a>
            ),
          })}
        </p>
        <Progress progress={progress} />
        {progress.review > 0 && (
          <Link
            href="/graded-sales"
            className="mt-1 inline-block min-h-11 content-center text-sm text-muted underline"
          >
            {t("toChoose", { count: progress.review })}
          </Link>
        )}
      </div>
    </section>
  );
}

export function Progress({ progress }: { progress: GradedSales["progress"] }) {
  const t = useTranslations("gradedSales");
  const { found, review, unknown, printings } = progress;
  return (
    <p className="mt-1 text-sm text-muted">
      {t("progress", { checked: found + review + unknown, printings, found })}
    </p>
  );
}
