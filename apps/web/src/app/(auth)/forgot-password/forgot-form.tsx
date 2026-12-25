"use client";

import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap } from "@/lib/api/client";

export function ForgotForm() {
  const t = useTranslations();
  const ask = useMutation({
    mutationFn: (email: string) =>
      unwrap(api.POST("/api/v1/auth/password/forgot", { body: { email } })),
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    ask.mutate(String(new FormData(event.currentTarget).get("email")).trim());
  };
  return (
    <div className="grid gap-8">
      {ask.isSuccess ? (
        <p role="status">{t("links.sent")}</p>
      ) : (
        <form onSubmit={onSubmit} className="grid gap-5">
          <p className="text-muted">{t("links.forgotBody")}</p>
          <ErrorNotice error={ask.error} />
          <TextField
            label={t("auth.email")}
            name="email"
            type="email"
            dir="ltr"
            autoComplete="username"
            required
          />
          <Button type="submit" busy={ask.isPending}>
            {t("links.send")}
          </Button>
        </form>
      )}
      <Link
        href="/login"
        className="text-sm font-semibold text-action underline underline-offset-4"
      >
        {t("links.back")}
      </Link>
    </div>
  );
}
