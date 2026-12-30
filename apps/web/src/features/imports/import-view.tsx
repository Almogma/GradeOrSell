"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { importJob, importReview } from "./queries";
import { ReportView } from "./report-view";
import { ReviewView } from "./review-view";

export function ImportView({ id }: { id: string }) {
  const t = useTranslations("imports");
  const job = useQuery(importJob(id));
  const isDraft = job.data?.status === "draft";
  const review = useQuery({ ...importReview(id), enabled: isDraft });
  const error = job.error ?? (isDraft ? review.error : null);
  if (error)
    return (
      <>
        <PageHeader title={t("title")} />
        <LoadError error={error} />
      </>
    );
  if (!job.data || (isDraft && !review.data)) return <Skeleton className="h-96" />;
  return isDraft && review.data ? (
    <ReviewView review={review.data} />
  ) : (
    <ReportView job={job.data} />
  );
}
