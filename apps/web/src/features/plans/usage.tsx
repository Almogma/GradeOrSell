"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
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
    <dl className="grid gap-4">
      <div>
        <dt className="text-sm text-muted">{t("plan")}</dt>
        <dd className="font-semibold">
          <bdi>{plan}</bdi>
        </dd>
      </div>
      <Row label={t("copies")} value={copies} show={count} />
      <Row label={t("photos")} value={photo_bytes} show={size} />
      {questions_today && <Row label={t("questions")} value={questions_today} show={count} />}
      {without.length > 0 && (
        <p className="text-sm text-muted">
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
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="font-semibold">
        {limit === null
          ? t("used", { used: show(used) })
          : t("usedOf", { used: show(used), limit: show(limit) })}
        {limit !== null && (
          <span aria-hidden="true" className="mt-1.5 block rounded-sm bg-raised">
            <span
              className="block h-2 rounded-e-sm bg-control"
              style={{ width: `${Math.min(1, limit ? used / limit : 1) * 100}%` }}
            />
          </span>
        )}
      </dd>
    </div>
  );
}
