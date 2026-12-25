"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleDashed } from "lucide-react";
import { useTranslations } from "next-intl";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap } from "@/lib/api/client";

/** Sources that answer about one card at a time, and how much of their quota is used. */
export function Connections() {
  const t = useTranslations("system");
  const found = useQuery({
    queryKey: ["system", "connections"],
    queryFn: () => unwrap(api.GET("/api/v1/admin/connections")),
  });
  if (!found.data) return <ErrorNotice error={found.error} />;
  return (
    <section aria-labelledby="connections-title" className="mt-12">
      <h2 id="connections-title" className="label-type mb-4 text-xl">
        {t("connections")}
      </h2>
      <ul className="grid gap-4 md:grid-cols-2">
        {found.data.map((item) => {
          const Icon = item.is_on ? CircleCheck : CircleDashed;
          return (
            <li key={item.key} className="rounded-xl border border-line bg-surface p-5">
              <h3 className="font-semibold">
                <bdi>{item.name}</bdi>
              </h3>
              <p className="mt-2 flex items-center gap-2 font-semibold">
                <Icon
                  size={18}
                  aria-hidden="true"
                  className={item.is_on ? "text-good" : "text-muted"}
                />
                {t(item.is_on ? "connectionOn" : "connectionOff")}
              </p>
              <p className="mt-1 text-sm break-words text-muted">
                {!item.is_on
                  ? t("connectionNeeds", { settings: item.settings_needed.join(", ") })
                  : item.calls_per_day === null
                    ? t("usedToday", { used: item.used_today })
                    : t("usedTodayOf", { used: item.used_today, limit: item.calls_per_day })}
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
