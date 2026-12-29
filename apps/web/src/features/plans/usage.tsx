"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Meter } from "@/components/ui/meter";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useSize } from "@/features/system/size";
import { api, unwrap } from "@/lib/api/client";

type Used = { used: number; limit: number | null };

/** How much of the plan is used. */
export function Usage() {
  const t = useTranslations("plans");
  const format = useFormatter();
  const size = useSize();
  const usage = useQuery({
    queryKey: ["usage"],
    queryFn: () => unwrap(api.GET("/api/v1/me/usage")),
  });
  if (usage.isPending) return <Skeleton className="h-32" />;
  if (usage.isError) return <ErrorNotice error={usage.error} />;
  const { plan, copies, photo_bytes, questions_today, without } = usage.data;
  const count = (value: number) => format.number(value);
  return (
    <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
      <div>
        <dt className="caption">{t("plan")}</dt>
        <dd className="font-semibold">
          <bdi>{plan}</bdi>
        </dd>
      </div>
      <Row label={t("copies")} value={copies} show={count} />
      <Row label={t("photos")} value={photo_bytes} show={size} />
      {questions_today && <Row label={t("questions")} value={questions_today} show={count} />}
      {without.length > 0 && (
        <p className="col-span-full text-sm text-muted">
          {t("notIncluded", {
            features: format.list(without.map((feature) => t(`feature_${feature}`))),
          })}
        </p>
      )}
    </dl>
  );
}

function Row({
  label,
  value: { used, limit },
  show,
}: {
  label: string;
  value: Used;
  show: (value: number) => string;
}) {
  const t = useTranslations("plans");
  return (
    <div>
      <dt className="caption">{label}</dt>
      <dd className="font-semibold">
        {limit === null
          ? t("used", { used: show(used) })
          : t("usedOf", { used: show(used), limit: show(limit) })}
        {limit !== null && <Meter share={limit ? used / limit : 1} className="mt-1.5" />}
      </dd>
    </div>
  );
}
