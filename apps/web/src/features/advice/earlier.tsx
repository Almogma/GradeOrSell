"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useMoney } from "@/features/cards/describe";
import type { PastAdvice } from "@/lib/api/client";
import { useReasons, Verdict } from "./describe";
import { pastAdvice } from "./queries";

/** How the advice changed, with what was said at the time. */
export function Earlier({ cardId }: { cardId: string }) {
  const t = useTranslations("advice");
  const past = useQuery(pastAdvice(cardId));
  // The first one only says where it started.
  if (!past.data || past.data.length < 2) return null;
  return (
    <details className="text-sm">
      <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
        {t("earlier")}
      </summary>
      <ol className="grid gap-3">
        {past.data.map((item) => (
          <EarlierAdvice key={item.created_at} {...item} />
        ))}
      </ol>
    </details>
  );
}

function EarlierAdvice({ created_at, currency, raw_value, advice }: PastAdvice) {
  const t = useTranslations("advice");
  const format = useFormatter();
  const raw = useMoney()(raw_value, currency);
  const [reason] = useReasons(currency)(advice);
  return (
    <li className="border-t border-line pt-2">
      <span className="flex flex-wrap justify-between gap-x-4">
        <Verdict category={advice.category} />
        <span className="text-muted">
          {raw && (
            <>
              <bdi>{t("raw", { amount: raw })}</bdi> ·{" "}
            </>
          )}
          <bdi>
            <time dateTime={created_at}>
              {format.dateTime(new Date(created_at), { dateStyle: "medium" })}
            </time>
          </bdi>
        </span>
      </span>
      <span className="block text-muted">{reason}</span>
    </li>
  );
}
