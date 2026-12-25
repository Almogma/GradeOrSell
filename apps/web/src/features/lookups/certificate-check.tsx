"use client";

import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import type { CopyInfo } from "@/lib/api/client";
import { certificate, lookups } from "./queries";

/** Asks PSA what it says about the certification number of this copy. */
export function CertificateCheck({ cardId, copy }: { cardId: string; copy: CopyInfo }) {
  const t = useTranslations("lookups");
  const available = useQuery(lookups);
  const [isAsked, setAsked] = useState(false);
  const found = useQuery({ ...certificate(cardId), enabled: isAsked });
  if (
    !available.data?.has_certificates ||
    copy.grading_company !== "PSA" ||
    !copy.certification_number
  ) {
    return null;
  }
  if (!isAsked) {
    return (
      <Button variant="secondary" className="mb-8" onClick={() => setAsked(true)}>
        {t("certificate")}
      </Button>
    );
  }
  if (found.isPending) return <Skeleton className="mb-8 h-24 max-w-3xl" />;
  if (found.isError) return <ErrorNotice error={found.error} />;
  const { subject, set_name, card_number, year, variety, population, population_higher } =
    found.data;
  const Icon = found.data.is_same_grade ? BadgeCheck : TriangleAlert;
  return (
    <section
      aria-label={t("certificate")}
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <p className="font-semibold">{t("certificateGrade", { grade: found.data.grade_text })}</p>
      <p className="text-sm text-muted">
        <bdi>{[year, set_name, card_number, subject, variety].filter(Boolean).join(" · ")}</bdi>
      </p>
      <p className="mt-3 flex items-center gap-2 text-sm">
        <Icon
          size={18}
          aria-hidden="true"
          className={found.data.is_same_grade ? "text-good" : "text-danger"}
        />
        {t(found.data.is_same_grade ? "sameGrade" : "otherGrade")}
      </p>
      {population !== null && (
        <p className="mt-1 text-sm">
          {t("population", { count: population, higher: population_higher ?? 0 })}
        </p>
      )}
    </section>
  );
}
