"use client";

import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Button, ButtonLink } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { useLinkToken } from "@/features/messages/link-token";
import { api, unwrap } from "@/lib/api/client";

/** Asks for a press, because mail programs open links by themselves to check them. */
export function ConfirmForm() {
  const t = useTranslations("links");
  const token = useLinkToken();
  const confirm = useMutation({
    mutationFn: (token: string) =>
      unwrap(api.POST("/api/v1/messages/email/confirm", { body: { token } })),
  });
  if (token === "") return <p role="alert">{t("incomplete")}</p>;
  if (confirm.isSuccess) {
    return (
      <div className="grid gap-5">
        <p role="status">{t("confirmed")}</p>
        <ButtonLink href="/">{t("toApp")}</ButtonLink>
      </div>
    );
  }
  return (
    <div className="grid gap-5">
      <p>{t("confirmBody")}</p>
      <ErrorNotice error={confirm.error} />
      <Button
        busy={confirm.isPending || token === null}
        onClick={() => token && confirm.mutate(token)}
      >
        {t("confirm")}
      </Button>
    </div>
  );
}
