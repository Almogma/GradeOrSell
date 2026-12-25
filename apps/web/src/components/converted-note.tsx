"use client";

import { useFormatter, useTranslations } from "next-intl";

/** Says where the exchange rates come from and from which day they are. */
export function ConvertedNote({ day }: { day: string }) {
  const t = useTranslations("common");
  const format = useFormatter();
  // A date without a time is the same day everywhere.
  const date = format.dateTime(new Date(day), { dateStyle: "medium", timeZone: "UTC" });
  return t("converted", { date });
}
