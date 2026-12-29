"use client";

import { useTranslations } from "next-intl";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  const t = useTranslations();
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center justify-items-start gap-3 p-6">
      <Logo />
      <h1 className="mt-4 text-3xl font-semibold">{t("common.errorTitle")}</h1>
      <p className="text-muted">{t("errors.service_unavailable")}</p>
      <Button onClick={retry}>{t("common.retry")}</Button>
    </main>
  );
}
