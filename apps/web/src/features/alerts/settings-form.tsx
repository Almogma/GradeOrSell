"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { CheckField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { toFraction, toPercent } from "@/features/grading/form";
import { api, unwrap, type AlertSettings } from "@/lib/api/client";
import { alertSettings } from "./queries";

export function SettingsForm({
  settings,
  onDone,
}: {
  settings: AlertSettings;
  onDone: () => void;
}) {
  const t = useTranslations();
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
    save.mutate({
      prices: form.has("prices"),
      min_change: toFraction(text("min_change")),
      min_value: text("min_value").replace(",", ".") || "0",
      advice: form.has("advice"),
      sources: form.has("sources"),
    });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <CheckField label={t("alerts.prices")} name="prices" defaultChecked={settings.prices} />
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
          pattern="\d{1,11}([.,]\d{1,4})?"
          defaultValue={settings.min_value}
          dir="ltr"
        />
      </div>
      <CheckField
        label={t("alerts.advice")}
        hint={t("alerts.adviceHint")}
        name="advice"
        defaultChecked={settings.advice}
      />
      <CheckField
        label={t("alerts.sources")}
        hint={t("alerts.sourcesHint")}
        name="sources"
        defaultChecked={settings.sources}
      />
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("common.save")}
      </Button>
    </form>
  );
}
