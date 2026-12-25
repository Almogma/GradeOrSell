"use client";

import { useMutation } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { CodeField } from "@/features/two-factor/fields";
import { api, unwrap, type CurrentUser } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";
import { rememberDisplay } from "@/lib/display-cookies";

type Values = { email: string; password: string; display_name: string; code?: string };

function isCodeRequest(error: unknown): boolean {
  return error instanceof ApiError && error.key === "second_factor_required";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  // The password was right and the account also asks for a code.
  const [needsCode, setNeedsCode] = useState(false);

  const submit = useMutation({
    mutationFn: async (values: Values): Promise<CurrentUser> => {
      if (mode === "login") return unwrap(api.POST("/api/v1/auth/login", { body: values }));
      const user = await unwrap(api.POST("/api/v1/auth/register", { body: values }));
      // Start from what the browser already knows. If this fails, the account still
      // exists and the same choices are in Settings.
      const { data } = await api.PATCH("/api/v1/me/preferences", {
        body: { locale, time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone },
      });
      return data ? { ...user, preferences: data } : user;
    },
    onError: (error) => {
      if (isCodeRequest(error)) setNeedsCode(true);
    },
    onSuccess: ({ preferences }) => {
      rememberDisplay(preferences);
      router.replace("/");
      router.refresh();
    },
  });

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const read = (name: string) => String(form.get(name) ?? "");
    submit.mutate({
      email: read("email").trim(),
      password: read("password"),
      display_name: read("name"),
      code: read("code").trim() || undefined,
    });
  };

  const rejected = submit.error instanceof ApiError ? submit.error.fields : [];
  const problem = (field: string, message: string) =>
    rejected.includes(field) ? message : undefined;
  const busy = submit.isPending || submit.isSuccess;

  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <ErrorNotice error={isCodeRequest(submit.error) ? null : submit.error} />
      {mode === "register" && (
        <TextField
          label={t("auth.name")}
          name="name"
          autoComplete="name"
          maxLength={80}
          required
          error={problem("display_name", t("fields.required"))}
        />
      )}
      <TextField
        label={t("auth.email")}
        name="email"
        type="email"
        dir="ltr"
        autoComplete="username"
        required
        error={problem("email", t("fields.email"))}
      />
      <TextField
        label={t("auth.password")}
        name="password"
        type="password"
        dir="ltr"
        autoComplete={mode === "login" ? "current-password" : "new-password"}
        minLength={mode === "register" ? 12 : undefined}
        maxLength={128}
        required
        hint={mode === "register" ? t("auth.passwordHint") : undefined}
        error={problem("password", t("fields.password"))}
      />
      {needsCode && (
        <CodeField label={t("twoFactor.code")} hint={t("twoFactor.codeHint")} autoFocus />
      )}
      <Button type="submit" busy={busy}>
        {t(mode === "login" ? "auth.signIn" : "auth.createAccount")}
      </Button>
    </form>
  );
}
