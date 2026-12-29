"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap, type Preferences } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";
import { rememberDisplay } from "@/lib/display-cookies";

const currencies = ["USD", "EUR", "GBP", "ILS", "JPY", "AUD", "CAD", "CHF"] as const;

function Done({ show, children }: { show: boolean; children: string }) {
  return (
    <p role="status" className="text-sm font-medium text-good">
      {show ? children : ""}
    </p>
  );
}

export function DisplayForm({
  preferences,
  timeZones,
}: {
  preferences: Preferences;
  timeZones: string[];
}) {
  const t = useTranslations();
  const router = useRouter();
  const currencyNames = new Intl.DisplayNames(useLocale(), { type: "currency" });
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: Preferences) => unwrap(api.PATCH("/api/v1/me/preferences", { body })),
    onSuccess: (saved) => {
      rememberDisplay(saved);
      // Every amount can be in another currency now.
      void client.invalidateQueries();
      router.refresh();
    },
  });

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    // Every value comes from a list below, and the API checks it again.
    save.mutate(Object.fromEntries(new FormData(event.currentTarget)) as Preferences);
  };
  // The saved zone can be an alias that the list leaves out.
  const zones = [...new Set([preferences.time_zone, "UTC", ...timeZones])].sort();

  return (
    <form onSubmit={onSubmit} onChange={() => save.reset()} className="grid gap-4 sm:grid-cols-2">
      <SelectField
        label={t("settings.language")}
        name="locale"
        defaultValue={preferences.locale}
        autoComplete="off"
      >
        <option value="en">English</option>
        <option value="he">עברית</option>
      </SelectField>
      <SelectField
        // The button at the top of every page can change it meanwhile.
        key={preferences.theme}
        label={t("settings.theme")}
        name="theme"
        defaultValue={preferences.theme}
      >
        <option value="system">{t("settings.themeSystem")}</option>
        <option value="light">{t("settings.themeLight")}</option>
        <option value="dark">{t("settings.themeDark")}</option>
      </SelectField>
      <SelectField
        label={t("settings.currency")}
        hint={t("settings.currencyHint")}
        name="currency"
        defaultValue={preferences.currency}
      >
        {currencies.map((code) => (
          <option key={code} value={code}>
            {code} · {currencyNames.of(code)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("settings.timeZone")}
        name="time_zone"
        defaultValue={preferences.time_zone}
      >
        {zones.map((zone) => (
          <option key={zone} value={zone}>
            {zone.replaceAll("_", " ")}
          </option>
        ))}
      </SelectField>
      <ErrorNotice error={save.error} />
      <div className="col-span-full flex items-center gap-4">
        <Button type="submit" busy={save.isPending}>
          {t("common.save")}
        </Button>
        <Done show={save.isSuccess}>{t("settings.saved")}</Done>
      </div>
    </form>
  );
}

export function PasswordForm({ email }: { email: string }) {
  const t = useTranslations();
  const change = useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      unwrap(api.POST("/api/v1/me/password", { body })),
  });

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    change.mutate(
      {
        current_password: String(values.get("current")),
        new_password: String(values.get("new")),
      },
      { onSuccess: () => form.reset() },
    );
  };
  const newIsInvalid =
    change.error instanceof ApiError && change.error.fields.includes("new_password");

  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      {/* Lets password managers update the right entry. */}
      <input type="hidden" name="username" autoComplete="username" value={email} readOnly />
      <TextField
        label={t("settings.currentPassword")}
        name="current"
        type="password"
        dir="ltr"
        autoComplete="current-password"
        maxLength={128}
        required
      />
      <TextField
        label={t("settings.newPassword")}
        name="new"
        type="password"
        dir="ltr"
        autoComplete="new-password"
        minLength={12}
        maxLength={128}
        required
        hint={t("auth.passwordHint")}
        error={newIsInvalid ? t("fields.password") : undefined}
      />
      <ErrorNotice error={change.error} />
      <div className="col-span-full flex flex-wrap items-center gap-4">
        <Button type="submit" variant="secondary" busy={change.isPending}>
          {t("settings.changePassword")}
        </Button>
        <Done show={change.isSuccess}>{t("settings.passwordChanged")}</Done>
      </div>
    </form>
  );
}
