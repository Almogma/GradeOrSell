"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { api, unwrap } from "@/lib/api/client";
import { useSize } from "./size";

/** What takes up space. Asked once, because counting the photos takes a while. */
export function Storage() {
  const t = useTranslations("system");
  const size = useSize();
  const use = useQuery({
    queryKey: ["system", "storage"],
    queryFn: () => unwrap(api.GET("/api/v1/admin/storage")),
  });
  return (
    <Panel title={t("storage")}>
      {use.isPending && <Skeleton className="h-40" />}
      {use.isError && <ErrorNotice error={use.error} onRetry={() => void use.refetch()} />}
      {use.data && (
        <dl className="grid gap-4 sm:grid-cols-2">
          <div>
            <dt className="caption">{t("photos")}</dt>
            <dd className="mt-0.5 text-sm font-medium">
              {t("photoUse", { count: use.data.photos, size: size(use.data.photo_bytes) })}
            </dd>
          </div>
          <div>
            <dt className="caption">{t("freeSpace")}</dt>
            <dd className="mt-0.5 text-sm font-medium">
              {use.data.free_bytes === null ? t("freeBucket") : size(use.data.free_bytes)}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="caption">{t("largestTables")}</dt>
            <dd className="mt-1">
              <ul className="grid gap-x-8 text-sm sm:grid-cols-2">
                {use.data.tables.map((table) => (
                  <li key={table.name} className="flex justify-between gap-4 py-0.5">
                    <bdi>{table.name}</bdi>
                    <span className="text-muted">{size(table.bytes)}</span>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        </dl>
      )}
    </Panel>
  );
}
