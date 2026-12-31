"use client";

import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import { WatchButton } from "@/features/watchlist/watch-button";
import { Figure, PrintingName, usePercent } from "./printing";
import type { Found, Ready } from "./queries";

/** Copies that have their PSA 10 already and cost less than others paid. Asking prices. */
export function ReadyTens({ ready, currency }: { ready: Found["ready"]; currency: string }) {
  const t = useTranslations("intelligence");
  const { offers, seen, waiting } = ready;
  return (
    <Panel title={t("ready")} note={t("readyNote")} flush>
      {offers.length > 0 && (
        <ul className="@container divide-y divide-line border-y border-line">
          {offers.map((offer) => (
            <Row key={offer.printing.id} offer={offer} currency={currency} />
          ))}
        </ul>
      )}
      <div className="grid gap-1 px-4 py-3 text-xs text-pretty text-muted">
        {offers.length === 0 && <p className="text-sm">{t("readyNone", { count: seen })}</p>}
        {waiting > 0 && <p>{t("readyWaiting", { count: waiting })}</p>}
        {offers.length > 0 && <p>{t("readyCheck")}</p>}
        <p>{t("readyFell")}</p>
      </div>
    </Panel>
  );
}

function Row({ offer, currency }: { offer: Ready; currency: string }) {
  const t = useTranslations("intelligence");
  const format = useFormatter();
  const money = useMoney();
  const percent = usePercent();
  const { graded, warnings } = offer;
  return (
    <li className="grid gap-3 px-4 py-3">
      <div className="grid items-center gap-x-6 gap-y-3 @min-[54rem]:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)_auto]">
        <PrintingName printing={offer.printing}>
          {warnings.length > 0 && (
            <p className="mt-1">
              <Badge tone="warn">{t("cautions", { count: warnings.length })}</Badge>
            </p>
          )}
        </PrintingName>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[30rem]:grid-cols-4">
          <Figure
            label={t("readyPrice")}
            note={`${t("cost")}: ${money(offer.paid, currency) ?? ""}`}
          >
            <bdi className="font-semibold">{money(offer.price, currency)}</bdi>
          </Figure>
          <Figure label={t("readyUsual")} note={t("sales", { count: graded.sales })}>
            <bdi>{money(graded.ten, currency, true)}</bdi>
          </Figure>
          <Figure label={t("readySaved")} note={t("readySavedNote")}>
            <bdi>{money(offer.saved, currency, true)}</bdi> ({percent(offer.saving)})
          </Figure>
          <Figure label={t("readyResold")} note={t("readyResoldNote")}>
            <Delta amount={Number(offer.if_resold)} currency={currency} isUnsure isEstimate />
          </Figure>
        </dl>
        <ButtonLink
          variant="secondary"
          href={offer.url}
          target="_blank"
          rel="noreferrer"
          className="justify-self-start"
        >
          {t("readyGo", { marketplace: offer.marketplace })}
          <ExternalLink size={14} aria-hidden="true" />
        </ButtonLink>
        <WatchButton
          card={offer.printing}
          prices={{
            raw: { amount: offer.raw, sales: null, is_sure: offer.is_raw_sound },
            "10": { amount: offer.graded.ten, sales: offer.graded.sales, is_sure: true },
          }}
          currency={currency}
        />
      </div>
      <div className="grid gap-0.5 text-xs text-muted">
        <p className="wrap-anywhere">
          <bdi>{offer.title}</bdi>
        </p>
        <p>
          {t("readySeen", {
            date: format.dateTime(new Date(offer.checked_at), {
              dateStyle: "medium",
              timeStyle: "short",
            }),
          })}
        </p>
        {warnings.map((warning) => (
          <p key={warning}>{t(`warning_${warning}`)}</p>
        ))}
      </div>
    </li>
  );
}
