"use client";

import { useQuery } from "@tanstack/react-query";
import { Newspaper, SlidersHorizontal } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Dialog } from "@/components/ui/dialog";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Stat, StatStrip } from "@/components/ui/stat";
import { toUpdates } from "@/features/alerts/groups";
import { alertSettings } from "@/features/alerts/queries";
import { SettingsForm } from "@/features/alerts/settings-form";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import type { DailySummary, SummaryMove, SummaryPicks } from "@/lib/api/client";
import { dailySummary } from "./queries";

/** What the message of this morning said, with a way to each card. */
export function DailySummaryView({ isAdmin }: { isAdmin: boolean }) {
  const t = useTranslations("dailySummary");
  const alerts = useTranslations("alerts");
  const [editing, setEditing] = useState(false);
  const found = useQuery(dailySummary);
  const settings = useQuery(alertSettings);
  const isOff = settings.data?.summary === false;
  return (
    <>
      <PageHeader
        title={t("title")}
        intro={isOff ? t("off") : t("intro")}
        actions={
          settings.data && (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <SlidersHorizontal size={16} aria-hidden="true" />
              {t("settings")}
            </Button>
          )
        }
      />
      {settings.data && (
        <Dialog open={editing} onOpenChange={setEditing} title={alerts("settings")}>
          <SettingsForm
            settings={settings.data}
            isAdmin={isAdmin}
            onDone={() => setEditing(false)}
          />
        </Dialog>
      )}
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data === null && (
        <Empty icon={Newspaper} title={t("noneTitle")}>
          {!isOff && t("none")}
        </Empty>
      )}
      {found.data && <Contents summary={found.data} />}
    </>
  );
}

function Contents({ summary }: { summary: DailySummary }) {
  const t = useTranslations("dailySummary");
  const alerts = useTranslations("alerts");
  const format = useFormatter();
  const { moves, grading, selling, prices_from } = summary;
  const moment = (at: string) =>
    format.dateTime(new Date(at), { dateStyle: "medium", timeStyle: "short" });
  const news = ({ new: count }: SummaryPicks) =>
    count === null ? t("firstTime") : t("new", { count });
  return (
    <div className="grid gap-4">
      <p className="text-sm text-muted">
        {t("written", { date: moment(summary.created_at), since: moment(summary.since) })}
        {prices_from && <> {t("oldPrices", { date: moment(prices_from) })}</>}
      </p>
      <StatStrip className="sm:grid-cols-3">
        <Stat
          label={t("change")}
          value={<Delta amount={Number(moves.change)} currency={moves.currency} />}
          note={t("changeNote")}
        />
        <Stat
          label={t("toSell")}
          value={format.number(selling.count)}
          note={selling.count > 0 && news(selling)}
        />
        <Stat
          label={t("toGrade")}
          value={format.number(grading.count)}
          note={grading.count > 0 && news(grading)}
        />
      </StatStrip>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <MovesPanel title={t("up")} moves={moves.up} currency={moves.currency} />
        <MovesPanel title={t("down")} moves={moves.down} currency={moves.currency} />
        <PicksPanel title={t("toSell")} picks={selling} href="/worth-selling" />
        <PicksPanel title={t("toGrade")} picks={grading} href="/worth-grading" />
      </div>
      {moves.doubtful.length > 0 && (
        <MovesPanel
          title={t("doubtful")}
          note={t("doubtfulNote", { count: moves.doubtful_count })}
          moves={moves.doubtful}
          currency={moves.currency}
          isUnsure
        />
      )}
      {summary.updates.length > 0 && (
        <Panel title={t("updates")} note={t("updatesNote")} flush>
          <ul className="divide-y divide-line border-t border-line">
            {summary.updates.map(({ kind, count }) => (
              <li key={kind}>
                <Link
                  href={toUpdates(kind)}
                  className="flex min-h-control items-center justify-between gap-4 px-4 py-2 text-sm hover:bg-raised"
                >
                  <span>{alerts(`kind_${kind}`)}</span>
                  <span className="font-semibold">{format.number(count)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <p className="max-w-prose text-xs text-muted">{t("note")}</p>
    </div>
  );
}

function MovesPanel({
  title,
  note,
  moves,
  currency,
  isUnsure = false,
}: {
  title: string;
  note?: string;
  moves: SummaryMove[];
  currency: string;
  isUnsure?: boolean;
}) {
  const t = useTranslations("dailySummary");
  const money = useMoney();
  return (
    <Panel title={title} note={note} flush>
      <Rows nothing={t("noMove")}>
        {moves.map(({ card, copies, before, amount, fraction }) => (
          <Row key={card.id} id={card.id} line={<CardLine card={card} copies={copies} />}>
            <span className="block font-semibold">
              <bdi>{money(amount, currency)}</bdi>
            </span>
            <Delta fraction={Number(fraction)} digits={1} isUnsure={isUnsure} />
            <span className="block text-xs text-muted">
              {t("was", { amount: money(before, currency) ?? "" })}
            </span>
          </Row>
        ))}
      </Rows>
    </Panel>
  );
}

function PicksPanel({ title, picks, href }: { title: string; picks: SummaryPicks; href: string }) {
  const t = useTranslations("dailySummary");
  const money = useMoney();
  const note = t(picks.new === null ? "best" : picks.new > 0 ? "picksNew" : "picksBest");
  return (
    <Panel
      title={title}
      note={picks.count > 0 && note}
      flush
      actions={
        <Link href={href} className="text-sm font-medium text-action hover:underline">
          {t("showAll")}
        </Link>
      }
    >
      <Rows nothing={t("nothing")}>
        {picks.items.map(({ card, amount, grade }) => (
          <Row key={card.id} id={card.id} line={<CardLine card={card} />}>
            <span className="block font-semibold">
              <bdi>{money(amount, picks.currency)}</bdi>
            </span>
            <span className="block text-xs text-muted">
              {grade ? t("atGrade", { grade }) : t("afterFees")}
            </span>
          </Row>
        ))}
      </Rows>
    </Panel>
  );
}

function Rows({ nothing, children }: { nothing: string; children: ReactNode[] }) {
  if (children.length === 0) return <p className="px-4 pb-4 text-sm text-muted">{nothing}</p>;
  return <ul className="divide-y divide-line border-t border-line">{children}</ul>;
}

function Row({ id, line, children }: { id: string; line: ReactNode; children: ReactNode }) {
  return (
    <li>
      <Link
        href={`/cards/${id}`}
        className="flex items-center justify-between gap-4 px-4 py-2.5 hover:bg-raised"
      >
        <span className="min-w-0">{line}</span>
        <span className="max-w-36 shrink-0 text-end text-sm">{children}</span>
      </Link>
    </li>
  );
}
