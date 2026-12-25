"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap, type TwoFactorSetup } from "@/lib/api/client";
import { CodeField, PasswordField, read } from "./fields";
import { QrCode } from "./qr-code";
import { RecoveryCodes } from "./recovery-codes";
import { twoFactorKey } from "./queries";

/** Password, then the phone, then the recovery codes. */
export function Setup({ onDone }: { onDone: () => void }) {
  const t = useTranslations("twoFactor");
  const start = useMutation({
    mutationFn: (password: string) =>
      unwrap(api.POST("/api/v1/me/two-factor/setup", { body: { password } })),
  });

  if (start.data) return <Connect setup={start.data} onDone={onDone} />;
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    start.mutate(read(event.currentTarget, "password"));
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <PasswordField />
      <ErrorNotice error={start.error} />
      <Button type="submit" busy={start.isPending}>
        {t("continue")}
      </Button>
    </form>
  );
}

function Connect({ setup, onDone }: { setup: TwoFactorSetup; onDone: () => void }) {
  const t = useTranslations("twoFactor");
  const client = useQueryClient();
  const confirm = useMutation({
    mutationFn: (code: string) =>
      unwrap(api.POST("/api/v1/me/two-factor/confirm", { body: { code } })),
    onSuccess: () => client.invalidateQueries({ queryKey: twoFactorKey }),
  });

  if (confirm.data) return <RecoveryCodes codes={confirm.data.recovery_codes} onDone={onDone} />;
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    confirm.mutate(read(event.currentTarget, "code"));
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <p>{t("scan")}</p>
      <QrCode value={setup.uri} label={t("qrCode")} />
      <p>
        <a href={setup.uri} className="font-semibold text-action underline">
          {t("openApp")}
        </a>
      </p>
      <TextField
        label={t("secret")}
        dir="ltr"
        className="font-mono text-sm"
        value={setup.secret}
        onFocus={(event) => event.currentTarget.select()}
        readOnly
      />
      <CodeField label={t("firstCode")} />
      <ErrorNotice error={confirm.error} />
      <Button type="submit" busy={confirm.isPending}>
        {t("turnOn")}
      </Button>
    </form>
  );
}
