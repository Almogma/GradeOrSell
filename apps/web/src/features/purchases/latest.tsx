"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Panel } from "@/components/ui/panel";
import { useToast } from "@/components/ui/toast";
import { useMoney } from "@/features/cards/describe";
import { api, unwrap } from "@/lib/api/client";
import { latestPurchases, refreshOthers, type Purchase } from "./queries";

/** What was recorded as bought together, to look back at and to take back. */
export function LatestPurchases({ onUndone }: { onUndone: () => void }) {
  const t = useTranslations("purchases");
  const format = useFormatter();
  const money = useMoney();
  const toast = useToast();
  const client = useQueryClient();
  const found = useQuery(latestPurchases);
  const [undoing, setUndoing] = useState<Purchase>();
  const undo = useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.DELETE("/api/v1/purchases/{purchase_id}", { params: { path: { purchase_id: id } } }),
      ),
    onSuccess: async () => {
      setUndoing(undefined);
      toast(t("undone"));
      onUndone();
      await refreshOthers(client);
    },
  });
  if (!found.data?.length) return null;
  return (
    <Panel title={t("latest")} note={t("latestNote")} flush className="mt-4">
      <ul className="divide-y divide-line border-t border-line">
        {found.data.map((purchase) => (
          <li
            key={purchase.id}
            className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 text-sm"
          >
            <div className="min-w-0">
              <p className="font-medium">
                {t.rich("totalFor", {
                  count: purchase.copies,
                  amount: () => <bdi>{money(purchase.total, purchase.currency)}</bdi>,
                })}
              </p>
              <p className="text-xs text-muted wrap-anywhere">
                {[
                  t(purchase.method === "value" ? "byValue" : "equally"),
                  purchase.acquired_on &&
                    format.dateTime(new Date(purchase.acquired_on), {
                      dateStyle: "medium",
                      timeZone: "UTC",
                    }),
                  purchase.source,
                ]
                  .filter(Boolean)
                  .map((part, index) => (
                    <span key={index}>
                      {index > 0 && " · "}
                      <bdi>{part}</bdi>
                    </span>
                  ))}
              </p>
            </div>
            <Button variant="quiet" onClick={() => setUndoing(purchase)}>
              {t("undo")}
            </Button>
          </li>
        ))}
      </ul>
      <Confirm
        open={undoing !== undefined}
        onClose={() => setUndoing(undefined)}
        title={t("undoQuestion")}
        body={t("undoBody")}
        action={t("undo")}
        onConfirm={() => undoing && undo.mutate(undoing.id)}
        busy={undo.isPending}
        error={undo.error}
      />
    </Panel>
  );
}
