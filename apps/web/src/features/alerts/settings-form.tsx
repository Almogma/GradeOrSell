"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTimeZone, useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { scale } from "@/features/buying/filters";
import { toFraction, toPercent } from "@/features/grading/form";
import { AMOUNT, plainAmount } from "@/lib/amounts";
import { api, unwrap, type AlertSettings } from "@/lib/api/client";
import { alertSettings } from "./queries";

const hours = Array.from({ length: 24 }, (_, hour) => hour);

export function SettingsForm({
  settings,
  isAdmin,
  onDone,
}: {
  settings: AlertSettings;
  isAdmin: boolean;
  onDone: () => void;
}) {
  const t = useTranslations();
  const zone = useTimeZone();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: AlertSettings) => unwrap(api.PUT("/api/v1/alerts/settings", { body })),
    onSuccess: (saved) => {
      client.setQueryData(alertSettings.queryKey, saved);
      onDone();
    },
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name)).trim();
    const amount = (name: string) => plainAmount(text(name)) || "0";
    save.mutate({
      prices: form.has("prices"),
      min_change: toFraction(text("min_change")),
      min_value: amount("min_value"),
      graded: form.has("graded"),
      gains: form.has("gains"),
      min_gain: amount("min_gain"),
      advice: form.has("advice"),
      buying: form.has("buying"),
      min_buy_gain: toFraction(text("min_buy_gain")),
      sources: form.has("sources"),
      server: isAdmin ? form.has("server") : settings.server,
      summary: form.has("summary"),
      summary_hour: Number(text("summary_hour")),
    });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <CheckField
        label={t("alerts.summary")}
        hint={t("alerts.summaryHint")}
        name="summary"
        defaultChecked={settings.summary}
      />
      <SelectField
        label={t("alerts.summaryHour")}
        hint={t("alerts.summaryHourHint", { zone: zone ?? "UTC" })}
        name="summary_hour"
        defaultValue={settings.summary_hour}
      >
        {hours.map((hour) => (
          <option key={hour} value={hour}>
            {String(hour).padStart(2, "0")}:00
          </option>
        ))}
      </SelectField>
      <CheckField label={t("alerts.prices")} name="prices" defaultChecked={settings.prices} />
      <CheckField
        label={t("alerts.graded")}
        hint={t("alerts.gradedHint")}
        name="graded"
        defaultChecked={settings.graded}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("alerts.minChange")}
          hint={t("alerts.minChangeHint")}
          name="min_change"
          type="number"
          min={5}
          max={1000}
          step="any"
          required
          defaultValue={toPercent(settings.min_change)}
          dir="ltr"
        />
        <TextField
          label={t("alerts.minValue")}
          hint={t("alerts.minValueHint")}
          name="min_value"
          inputMode="decimal"
          pattern={AMOUNT}
          defaultValue={settings.min_value}
          dir="ltr"
        />
      </div>
      <CheckField
        label={t("alerts.gains")}
        hint={t("alerts.gainsHint")}
        name="gains"
        defaultChecked={settings.gains}
      />
      <TextField
        label={t("alerts.minGain")}
        name="min_gain"
        inputMode="decimal"
        pattern={AMOUNT}
        defaultValue={settings.min_gain}
        dir="ltr"
      />
      <CheckField
        label={t("alerts.advice")}
        hint={t("alerts.adviceHint")}
        name="advice"
        defaultChecked={settings.advice}
      />
      <CheckField
        label={t("alerts.buying")}
        hint={t("alerts.buyingHint")}
        name="buying"
        defaultChecked={settings.buying}
      />
      <TextField
        label={t("alerts.minBuyGain")}
        hint={t("alerts.minBuyGainHint")}
        name="min_buy_gain"
        type="number"
        min={scale.min}
        max={scale.max}
        step={1}
        required
        defaultValue={toPercent(settings.min_buy_gain)}
        dir="ltr"
      />
      <CheckField
        label={t("alerts.sources")}
        hint={t("alerts.sourcesHint")}
        name="sources"
        defaultChecked={settings.sources}
      />
      {isAdmin && (
        <CheckField
          label={t("alerts.server")}
          hint={t("alerts.serverHint")}
          name="server"
          defaultChecked={settings.server}
        />
      )}
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("common.save")}
      </Button>
    </form>
  );
}
