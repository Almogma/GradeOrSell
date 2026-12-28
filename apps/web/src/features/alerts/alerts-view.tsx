"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, SlidersHorizontal } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { CheckField, SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { CardLine } from "@/features/cards/card-line";
import { api, unwrap, type Alert } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import {
  alertList,
  alertSettings,
  alertsKey,
  PAGE_SIZE,
  unreadAlerts,
  type AlertFilters,
} from "./queries";
import { SettingsForm } from "./settings-form";

const kinds = ["price", "graded", "gain", "advice", "target", "source", "server"] as const;

/** What changed in the market since the last visit, from the newest. */
export function AlertsView({ isAdmin }: { isAdmin: boolean }) {
  const t = useTranslations();
  const client = useQueryClient();
  const [filters, setFilters] = useState<AlertFilters>({ kind: "", unread: false, page: 1 });
  const [editing, setEditing] = useState(false);
  const found = useQuery(alertList(filters));
  const unread = useQuery(unreadAlerts);
  const settings = useQuery(alertSettings);
  const read = useMutation({
    mutationFn: (ids: string[] | null) =>
      unwrap(api.POST("/api/v1/alerts/read", { body: { ids } })),
    onSuccess: () => client.invalidateQueries({ queryKey: alertsKey }),
  });
  const show = (change: Partial<AlertFilters>) => setFilters({ ...filters, page: 1, ...change });
  const shownKinds = kinds.filter((kind) => isAdmin || kind !== "server");
  const total = found.data?.total ?? 0;

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl min-w-0">
          <h1 className="label-type text-3xl">{t("alerts.title")}</h1>
          <p className="mt-2 text-muted">
            {t("alerts.intro")}{" "}
            <Link
              href="/settings#messages"
              className="font-semibold text-action underline underline-offset-4"
            >
              {t("alerts.outside")}
            </Link>
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {Boolean(unread.data?.count) && (
            <Button variant="secondary" busy={read.isPending} onClick={() => read.mutate(null)}>
              <CheckCheck size={18} aria-hidden="true" />
              {t("alerts.readAll")}
            </Button>
          )}
          {settings.data && (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <SlidersHorizontal size={18} aria-hidden="true" />
              {t("alerts.settings")}
            </Button>
          )}
        </div>
      </div>
      {settings.data && (
        <Dialog open={editing} onOpenChange={setEditing} title={t("alerts.settings")}>
          <SettingsForm
            settings={settings.data}
            isAdmin={isAdmin}
            onDone={() => setEditing(false)}
          />
        </Dialog>
      )}

      <div className="mb-5 grid max-w-xl gap-3 sm:grid-cols-2 sm:items-end">
        <SelectField
          label={t("alerts.kind")}
          value={filters.kind}
          onChange={(event) => show({ kind: event.target.value as AlertFilters["kind"] })}
        >
          <option value="">{t("cards.allStates")}</option>
          {shownKinds.map((kind) => (
            <option key={kind} value={kind}>
              {t(`alerts.kind_${kind}`)}
            </option>
          ))}
        </SelectField>
        <CheckField
          label={t("alerts.onlyUnread")}
          checked={filters.unread}
          onChange={(event) => show({ unread: event.target.checked })}
        />
      </div>
      <ErrorNotice error={read.error} />
      {found.isPending && <Skeleton className="h-72" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && total === 0 && (
        <p className="py-6 text-muted">
          {filters.kind || filters.unread ? t("alerts.noMatch") : t("alerts.empty")}
        </p>
      )}
      {found.data && total > 0 && (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
            {found.data.items.map((alert) => (
              <Row
                key={alert.id}
                alert={alert}
                onOpen={() => !alert.is_read && read.mutate([alert.id])}
              />
            ))}
          </ul>
          <Pager
            page={filters.page}
            pages={Math.ceil(total / PAGE_SIZE)}
            onChange={(page) => setFilters({ ...filters, page })}
          />
        </>
      )}
    </>
  );
}

function Row({ alert, onOpen }: { alert: Alert; onOpen: () => void }) {
  const t = useTranslations("alerts");
  const format = useFormatter();
  const sentence = useSentence();
  const { card } = alert;
  const content = (
    <>
      <span
        aria-hidden="true"
        className={cn("mt-2 size-2 rounded-full", alert.is_read ? "bg-transparent" : "bg-action")}
      />
      <span className="min-w-0">
        {!alert.is_read && <span className="sr-only">{t("new")}: </span>}
        <span className={cn("block", !alert.is_read && "font-semibold")}>{sentence(alert)}</span>
        {card && (
          <span className="mt-1 block text-sm">
            <CardLine card={card} />
          </span>
        )}
      </span>
      <time dateTime={alert.created_at} className="text-sm text-muted max-sm:col-start-2">
        {format.dateTime(new Date(alert.created_at), { dateStyle: "medium", timeStyle: "short" })}
      </time>
    </>
  );
  const layout =
    "grid w-full grid-cols-[0.5rem_1fr] gap-x-4 gap-y-1 px-4 py-3 text-start sm:grid-cols-[0.5rem_1fr_auto]";
  return (
    <li>
      {card ? (
        <Link href={`/cards/${card.id}`} onClick={onOpen} className={cn(layout, "hover:bg-raised")}>
          {content}
        </Link>
      ) : (
        <div className={layout}>{content}</div>
      )}
    </li>
  );
}

function useSentence() {
  const t = useTranslations("alerts");
  const advice = useTranslations("advice");
  const format = useFormatter();
  const amounts = (move: { before: string; amount: string; currency: string }) => {
    const money = (amount: string) =>
      format.number(Number(amount), { style: "currency", currency: move.currency });
    return { before: money(move.before), now: money(move.amount) };
  };
  return ({ price, graded, gain, advice: change, source, server, target }: Alert) => {
    if (target) {
      const money = (amount: string) =>
        format.number(Number(amount), { style: "currency", currency: target.currency });
      return t(target.direction === "above" ? "targetAbove" : "targetBelow", {
        target: money(target.target),
        now: money(target.amount),
      });
    }
    const move = price ?? graded;
    if (move) {
      const fraction = Number(move.fraction);
      const [up, down] = price
        ? (["priceUp", "priceDown"] as const)
        : (["gradedUp", "gradedDown"] as const);
      return t(fraction > 0 ? up : down, {
        // The sentence says the direction.
        change: format.number(Math.abs(fraction), { style: "percent", maximumFractionDigits: 0 }),
        ...amounts(move),
      });
    }
    if (gain) return t("gainUp", amounts(gain));
    if (change) {
      return t("adviceChanged", { before: advice(change.before), now: advice(change.now) });
    }
    if (server) {
      const isHere = server.copy_kind === "here";
      return server.last
        ? t(isHere ? "backupLate" : "offsiteLate", {
            date: format.dateTime(new Date(server.last), { dateStyle: "medium" }),
          })
        : t(isHere ? "backupNever" : "offsiteNever");
    }
    return source
      ? t("sourceSilent", {
          name: source.provider.toUpperCase(),
          date: format.dateTime(new Date(source.last_seen), { dateStyle: "medium" }),
        })
      : null;
  };
}
