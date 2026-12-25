"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap } from "@/lib/api/client";
import { messages } from "./queries";
import { Way } from "./way";

const ASK_EVERY = 4000;

export function TelegramWay({ isReady }: { isReady: boolean }) {
  const t = useTranslations("messages");
  const connect = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/messages/telegram")),
  });
  if (!isReady) return <Way name={t("telegram")} explanation={t("notReady")} />;
  if (connect.data) {
    return (
      <Way
        name={t("telegram")}
        explanation={
          <>
            {t("telegramStep")} <WaitForStart />
          </>
        }
      >
        <a
          href={connect.data.url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex min-h-11 items-center justify-center rounded-md bg-action px-4 text-sm font-semibold text-on-action hover:bg-action-hover"
        >
          {t("openTelegram")}
        </a>
      </Way>
    );
  }
  return (
    <Way
      name={t("telegram")}
      explanation={
        <>
          {t("telegramOff")}
          <ErrorNotice error={connect.error} />
        </>
      }
    >
      <Button variant="secondary" busy={connect.isPending} onClick={() => connect.mutate()}>
        {t("connectTelegram")}
      </Button>
    </Way>
  );
}

/** Asks until the chat is there. Then the list has it, and this is gone. */
function WaitForStart() {
  const t = useTranslations("messages");
  const client = useQueryClient();
  const { dataUpdatedAt } = useQuery({
    queryKey: ["telegram-check"],
    queryFn: async () => {
      await unwrap(api.POST("/api/v1/messages/telegram/check"));
      return true;
    },
    refetchInterval: ASK_EVERY,
    gcTime: 0,
  });
  useEffect(() => {
    if (dataUpdatedAt) void client.invalidateQueries({ queryKey: messages.queryKey, exact: true });
  }, [client, dataUpdatedAt]);
  return <span>{t("telegramWaiting")}</span>;
}
