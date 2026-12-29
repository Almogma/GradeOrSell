"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ErrorNotice } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { Status } from "@/components/ui/status";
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
    <Panel title={t("connections")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {found.data.map((item) => (
          <li key={item.key} className="flex flex-wrap justify-between gap-x-4 px-4 py-2.5">
            <h3 className="text-sm font-medium">
              <bdi>{item.name}</bdi>
            </h3>
            <Status state={item.is_on ? "good" : "off"}>
              {t(item.is_on ? "connectionOn" : "connectionOff")}
            </Status>
            <p className="basis-full text-xs wrap-anywhere text-muted">
              {!item.is_on
                ? t("connectionNeeds", { settings: item.settings_needed.join(", ") })
                : item.calls_per_day === null
                  ? t("usedToday", { used: item.used_today })
                  : t("usedTodayOf", { used: item.used_today, limit: item.calls_per_day })}
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
