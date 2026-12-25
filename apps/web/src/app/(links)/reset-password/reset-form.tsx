"use client";

import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { useLinkToken } from "@/features/messages/link-token";
import { api, unwrap } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";

export function ResetForm() {
  const t = useTranslations();
  const token = useLinkToken();
  const reset = useMutation({
    mutationFn: (body: { token: string; new_password: string }) =>
      unwrap(api.POST("/api/v1/auth/password/reset", { body })),
  });
  if (token === "") return <p role="alert">{t("links.incomplete")}</p>;
  if (reset.isSuccess) {
    return (
      <div className="grid gap-5">
        <p role="status">{t("links.resetDone")}</p>
        <ButtonLink href="/login">{t("links.signIn")}</ButtonLink>
      </div>
    );
  }
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password"));
    if (token) reset.mutate({ token, new_password: password });
  };
  const isRejected = reset.error instanceof ApiError && reset.error.fields.includes("new_password");
  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <ErrorNotice error={reset.error} />
      <TextField
        label={t("settings.newPassword")}
        name="password"
        type="password"
        dir="ltr"
        autoComplete="new-password"
        minLength={12}
        maxLength={128}
        required
        hint={t("auth.passwordHint")}
        error={isRejected ? t("fields.password") : undefined}
      />
      <Button type="submit" busy={reset.isPending || token === null}>
        {t("links.reset")}
      </Button>
    </form>
  );
}
