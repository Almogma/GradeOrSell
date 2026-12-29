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
      className="mb-4 panel px-4 py-3 text-sm"
    >
        <p className="font-medium">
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
            className="font-medium text-action hover:underline"
          >
            {t("toChoose", { count: progress.review })}
          </Link>
        )}
    </section>
  );
}

export function Progress({ progress }: { progress: GradedSales["progress"] }) {
  const t = useTranslations("gradedSales");
  const { found, review, unknown, printings } = progress;
  return (
    <p className="text-muted">
      {t("progress", { checked: found + review + unknown, printings, found })}
    </p>
  );
}
