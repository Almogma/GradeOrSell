"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellOff, CheckCheck, Newspaper, SlidersHorizontal } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { noFilters, toAddress } from "@/features/buying/filters";
import { CardLine } from "@/features/cards/card-line";
import { useLanguageName } from "@/features/cards/describe";
import { gameList } from "@/features/cards/queries";
import type { Check, Job } from "@/features/intelligence/queries";
import { api, unwrap, type Alert } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { cn } from "@/lib/cn";
import { kindsOf } from "./groups";
import {
  alertList,
  alertSettings,
  alertsKey,
  PAGE_SIZE,
  unreadAlerts,
  type AlertFilters,
} from "./queries";
import { SettingsForm } from "./settings-form";

/** What asks for something leads, and what is only good to know waits beside it. */
export function AlertsView({
  isAdmin,
  initial,
}: {
  isAdmin: boolean;
  initial: Pick<AlertFilters, "group" | "kind">;
}) {
  const t = useTranslations();
  const client = useQueryClient();
  const [filters, setFilters] = useState<AlertFilters>({ ...initial, unread: false, page: 1 });
  const [editing, setEditing] = useState(false);
  const found = useQuery(alertList(filters));
  const unread = useQuery(unreadAlerts);
  const settings = useQuery(alertSettings);
  const read = useMutation({
    mutationFn: (body: components["schemas"]["ReadAlerts"]) =>
      unwrap(api.POST("/api/v1/alerts/read", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: alertsKey }),
  });
  const show = (change: Partial<AlertFilters>) => setFilters({ ...filters, page: 1, ...change });
  const isAction = filters.group === "action";
  const unreadHere = (isAction ? unread.data?.count : unread.data?.updates) ?? 0;
  const shownKinds = kindsOf[filters.group].filter(
    (kind) => isAdmin || (kind !== "server" && kind !== "health"),
  );
  const total = found.data?.total ?? 0;

  return (
    <>
      <PageHeader
        title={t("alerts.title")}
        intro={
          <>
            {t("alerts.intro")}{" "}
            <Link href="/settings#messages" className="font-medium text-action hover:underline">
              {t("alerts.outside")}
            </Link>
          </>
        }
        actions={
          <>
            {unreadHere > 0 && (
              <Button
                variant="secondary"
                busy={read.isPending}
                onClick={() => read.mutate({ ids: null, group: filters.group })}
              >
                <CheckCheck size={16} aria-hidden="true" />
                {t("alerts.readAll")}
              </Button>
            )}
            <ButtonLink href="/daily-summary" variant="secondary">
              <Newspaper size={16} aria-hidden="true" />
              {t("alerts.summary")}
            </ButtonLink>
            {settings.data && (
              <Button variant="secondary" onClick={() => setEditing(true)}>
                <SlidersHorizontal size={16} aria-hidden="true" />
                {t("alerts.settings")}
              </Button>
            )}
          </>
        }
      />
      {settings.data && (
        <Dialog open={editing} onOpenChange={setEditing} title={t("alerts.settings")}>
          <SettingsForm
            settings={settings.data}
            isAdmin={isAdmin}
            onDone={() => setEditing(false)}
          />
        </Dialog>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Segmented
          label={t("alerts.group")}
          value={filters.group}
          onChange={(group) => show({ group, kind: "" })}
          options={[
            {
              value: "action",
              label: unread.data?.count
                ? t("alerts.actionCount", { count: unread.data.count })
                : t("alerts.action"),
            },
            { value: "update", label: t("alerts.updates") },
          ]}
        />
        <Segmented
          label={t("alerts.onlyUnread")}
          value={filters.unread ? "unread" : "all"}
          onChange={(value) => show({ unread: value === "unread" })}
          options={[
            { value: "all", label: t("alerts.all") },
            { value: "unread", label: t("alerts.unread") },
          ]}
        />
        <Select
          label={t("alerts.kind")}
          value={filters.kind}
          isActive={filters.kind !== ""}
          onChange={(event) => show({ kind: event.target.value as AlertFilters["kind"] })}
        >
          <option value="">{t("alerts.allKinds")}</option>
          {shownKinds.map((kind) => (
            <option key={kind} value={kind}>
              {t(`alerts.kind_${kind}`)}
            </option>
          ))}
        </Select>
      </div>
      {!isAction && <p className="mb-3 text-sm text-muted">{t("alerts.updatesNote")}</p>}
      <ErrorNotice error={read.error} />
      {found.isPending && <Skeleton className="h-72" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && total === 0 && (
        <Empty
          icon={BellOff}
          title={
            filters.kind || filters.unread
              ? t("alerts.noMatch")
              : t(isAction ? "alerts.nothingToDo" : "alerts.empty")
          }
        />
      )}
      {found.data && total > 0 && (
        <>
          <ul className="divide-y divide-line overflow-hidden panel">
            {found.data.items.map((alert) => (
              <Row
                key={alert.id}
                alert={alert}
                onOpen={() => !alert.is_read && read.mutate({ ids: [alert.id] })}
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
  const language = useLanguageName();
  const { card, buy, watch } = alert;
  const named = buy ?? watch;
  const href = card ? `/cards/${card.id}` : buy ? placeToBuy(buy) : watch && "/watchlist";
  const content = (
    <>
      <span
        aria-hidden="true"
        className={cn("mt-1.5 size-2 rounded-full", alert.is_read ? "bg-transparent" : "bg-action")}
      />
      <span className="min-w-0">
        {!alert.is_read && <span className="sr-only">{t("new")}: </span>}
        <span className={cn("block text-sm", !alert.is_read && "font-medium")}>
          {sentence(alert)}
        </span>
        {card && (
          <span className="mt-1 block text-sm">
            <CardLine card={card} />
          </span>
        )}
        {named && (
          <span className="mt-1 block text-sm wrap-anywhere">
            <bdi className="font-medium">
              {named.name} {named.number}
            </bdi>{" "}
            <span className="text-muted">
              {[named.version, named.set_name, language(named.language)]
                .filter(Boolean)
                .map((part, index) => (
                  <span key={index}>
                    {" · "}
                    <bdi>{part}</bdi>
                  </span>
                ))}
            </span>
          </span>
        )}
      </span>
      <time dateTime={alert.created_at} className="text-xs text-muted max-sm:col-start-2">
        {format.dateTime(new Date(alert.created_at), { dateStyle: "medium", timeStyle: "short" })}
      </time>
    </>
  );
  const layout =
    "grid w-full grid-cols-[0.5rem_1fr] gap-x-3 gap-y-1 px-4 py-2.5 text-start sm:grid-cols-[0.5rem_1fr_auto]";
  return (
    <li>
      {href ? (
        <Link href={href} onClick={onOpen} className={cn(layout, "hover:bg-raised")}>
          {content}
        </Link>
      ) : (
        <div className={layout}>{content}</div>
      )}
    </li>
  );
}

/** The card on the page "What to buy", where eBay can be asked for offers. */
function placeToBuy({ name, number, wanted }: NonNullable<Alert["buy"]>) {
  const q = `${name} ${number}`.trim().slice(0, 100);
  return toAddress({ ...noFilters, q, gain: Math.floor(Number(wanted) * 100) });
}

const LATE = {
  here: ["backupLate", "backupNever"],
  elsewhere: ["offsiteLate", "offsiteNever"],
  ranking: ["rankingLate", "rankingNever"],
} as const;

function useSentence() {
  const t = useTranslations("alerts");
  const advice = useTranslations("advice");
  const language = useLanguageName();
  const intelligence = useTranslations("health");
  const { data: games } = useQuery(gameList);
  const format = useFormatter();
  const amounts = (move: { before: string; amount: string; currency: string }) => {
    const money = (amount: string) =>
      format.number(Number(amount), { style: "currency", currency: move.currency });
    return { before: money(move.before), now: money(move.amount) };
  };
  return ({
    price,
    graded,
    gain,
    advice: change,
    source,
    server,
    target,
    buy,
    watch,
    health,
  }: Alert) => {
    if (health) {
      const { problem, subject, since } = health;
      const date = since && format.dateTime(new Date(since), { dateStyle: "medium" });
      if (problem === "queue") return t("queueLong");
      if (problem === "update") return t("updateFailed", { date: date ?? "" });
      if (problem === "discrepancy") {
        return t("discrepancy", { what: intelligence(`check_${subject as Check}`) });
      }
      if (problem === "job") {
        const work = intelligence(`worker_${subject as Job["worker"]}`);
        return date ? t("jobLate", { work, date }) : t("jobNever", { work });
      }
      const [slug = "", code = ""] = subject.split(" ");
      return t("rankingUnusual", {
        game: games?.find((game) => game.slug === slug)?.name ?? slug,
        language: language(code),
        date: date ?? "",
      });
    }
    if (watch) {
      const money = (amount: string) =>
        format.number(Number(amount), { style: "currency", currency: watch.currency });
      const text = t(watch.direction === "above" ? "watchAbove" : "watchBelow", {
        grade: watch.grade === "10" ? "PSA 10" : "RAW",
        target: money(watch.target),
        now: money(watch.amount),
      });
      return watch.sales === null ? text : `${text} ${t("watchSales", { count: watch.sales })}`;
    }
    if (target) {
      const money = (amount: string) =>
        format.number(Number(amount), { style: "currency", currency: target.currency });
      return t(target.direction === "above" ? "targetAbove" : "targetBelow", {
        target: money(target.target),
        now: money(target.amount),
      });
    }
    if (buy) {
      const percent = (fraction: string) =>
        format.number(Number(fraction), {
          style: "percent",
          maximumFractionDigits: 0,
          signDisplay: "exceptZero",
        });
      const { before, now } = amounts(buy);
      return t("worthThePrice", {
        before,
        now,
        most: format.number(Number(buy.most), { style: "currency", currency: buy.currency }),
        gain: percent(buy.gain),
        average: percent(buy.average),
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
      const [late, never] = LATE[server.copy_kind];
      return server.last
        ? t(late, { date: format.dateTime(new Date(server.last), { dateStyle: "medium" }) })
        : t(never);
    }
    if (source?.game) {
      return t("marketSilent", {
        name: source.provider.toUpperCase(),
        game: games?.find((game) => game.slug === source.game)?.name ?? source.game,
        language: language(source.language ?? ""),
        date: format.dateTime(new Date(source.last_seen), { dateStyle: "medium" }),
      });
    }
    return source
      ? t("sourceSilent", {
          name: source.provider.toUpperCase(),
          date: format.dateTime(new Date(source.last_seen), { dateStyle: "medium" }),
        })
      : null;
  };
}
