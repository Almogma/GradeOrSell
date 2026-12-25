"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap } from "@/lib/api/client";
import { pushState, subscribe } from "./browser-push";
import { Destinations } from "./destinations";
import { messages } from "./queries";
import { TelegramWay } from "./telegram-way";
import { Way } from "./way";

/** Where alerts go besides the application: this device, Telegram and email. */
export function MessagesSettings({ email }: { email: string }) {
  const t = useTranslations("messages");
  const found = useQuery(messages);

  if (found.isPending) return <Skeleton className="h-64" />;
  if (found.isError)
    return <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />;
  const { destinations, email_ready, telegram_ready, push_key } = found.data;
  const has = (channel: string) => destinations.some((item) => item.channel === channel);
  return (
    <div className="grid gap-6">
      <p className="text-muted">
        {t("intro")}{" "}
        <Link href="/alerts" className="font-semibold text-action underline underline-offset-4">
          {t("what")}
        </Link>
      </p>
      <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
        <DeviceWay serverKey={push_key} known={destinations.map((item) => item.address_hash)} />
        {!has("telegram") && <TelegramWay isReady={telegram_ready} />}
        {!has("email") && <EmailWay isReady={email_ready} email={email} />}
      </ul>
      {destinations.length > 0 && <Destinations items={destinations} />}
    </div>
  );
}

const explanations = {
  on: "pushOn",
  off: "pushOff",
  denied: "pushDenied",
  "needs-install": "pushInstall",
  missing: "pushMissing",
} as const;

function DeviceWay({ serverKey, known }: { serverKey: string; known: string[] }) {
  const t = useTranslations("messages");
  const client = useQueryClient();
  const state = useQuery({
    queryKey: [...messages.queryKey, "browser", serverKey, known],
    queryFn: () => pushState(serverKey, known),
    placeholderData: (previous) => previous,
  });
  const turnOn = useMutation({
    mutationFn: async () => {
      const body = await subscribe(serverKey);
      if (body) await unwrap(api.POST("/api/v1/messages/browsers", { body }));
    },
    onSettled: () => client.invalidateQueries({ queryKey: messages.queryKey }),
  });
  return (
    <Way
      name={t("push")}
      explanation={
        <>
          {state.data && t(explanations[state.data])}
          <ErrorNotice error={turnOn.error} />
        </>
      }
    >
      {state.data === "off" && (
        <Button variant="secondary" busy={turnOn.isPending} onClick={() => turnOn.mutate()}>
          {t("turnOnDevice")}
        </Button>
      )}
    </Way>
  );
}

function EmailWay({ isReady, email }: { isReady: boolean; email: string }) {
  const t = useTranslations("messages");
  const ask = useMutation({ mutationFn: () => unwrap(api.POST("/api/v1/messages/email")) });
  if (!isReady) return <Way name={t("email")} explanation={t("notReady")} />;
  return (
    <Way
      name={t("email")}
      explanation={
        <>
          {t.rich(ask.isSuccess ? "emailSent" : "emailOff", {
            address: () => <bdi className="break-words">{email}</bdi>,
          })}
          <ErrorNotice error={ask.error} />
        </>
      }
    >
      {!ask.isSuccess && (
        <Button variant="secondary" busy={ask.isPending} onClick={() => ask.mutate()}>
          {t("turnOnEmail")}
        </Button>
      )}
    </Way>
  );
}
