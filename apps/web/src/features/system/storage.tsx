"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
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
    <section aria-labelledby="storage-title" className="mt-12">
      <h2 id="storage-title" className="label-type mb-4 text-xl">
        {t("storage")}
      </h2>
      {use.isPending && <Skeleton className="h-40" />}
      {use.isError && <ErrorNotice error={use.error} onRetry={() => void use.refetch()} />}
      {use.data && (
        <dl className="grid gap-5 rounded-xl border border-line bg-surface p-5 sm:grid-cols-2">
          <div>
            <dt className="text-sm text-muted">{t("photos")}</dt>
            <dd className="mt-1 font-semibold">
              {t("photoUse", { count: use.data.photos, size: size(use.data.photo_bytes) })}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-muted">{t("freeSpace")}</dt>
            <dd className="mt-1 font-semibold">
              {use.data.free_bytes === null ? t("freeBucket") : size(use.data.free_bytes)}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-sm text-muted">{t("largestTables")}</dt>
            <dd className="mt-1">
              <ul className="grid gap-x-8 text-sm sm:grid-cols-2">
                {use.data.tables.map((table) => (
                  <li key={table.name} className="flex justify-between gap-4 py-1">
                    <bdi>{table.name}</bdi>
                    <span className="text-muted">{size(table.bytes)}</span>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        </dl>
      )}
    </section>
  );
}
