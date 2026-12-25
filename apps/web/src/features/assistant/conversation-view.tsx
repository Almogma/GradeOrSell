"use client";

import { useQuery } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import type { AssistantQuestion } from "@/lib/api/client";
import { Answer } from "./answer";
import { AskForm } from "./ask-form";
import { assistant, conversation, useForget } from "./queries";

export function ConversationView({ id }: { id: string }) {
  const t = useTranslations("assistant");
  const found = useQuery(conversation(id));
  const isOn = useQuery(assistant).data?.is_on;
  const [isForgetting, setForgetting] = useState(false);
  const forget = useForget(id);
  const isWaiting = found.data?.some((item) => item.status === "waiting") ?? false;
  return (
    <div className="grid max-w-3xl gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/assistant" className="font-semibold text-action hover:underline">
            {t("back")}
          </Link>
          <h1 className="label-type text-3xl">{t("title")}</h1>
        </div>
        {found.data && (
          <Button variant="quiet" onClick={() => setForgetting(true)}>
            {t("forget")}
          </Button>
        )}
      </div>
      <ErrorNotice error={found.error} onRetry={() => found.refetch()} />
      {found.isPending && <Skeleton className="h-40" />}
      {found.data && (
        <ol className="grid gap-8" aria-live="polite">
          {found.data.map((item) => (
            <li key={item.id} className="grid gap-3">
              <h2 dir="auto" className="font-semibold break-words whitespace-pre-wrap">
                {item.question}
              </h2>
              <Outcome item={item} />
            </li>
          ))}
        </ol>
      )}
      {found.data && isOn && <AskForm conversationId={id} isWaiting={isWaiting} />}
      <Confirm
        open={isForgetting}
        onClose={() => setForgetting(false)}
        title={t("forgetQuestion")}
        body={t("forgetBody")}
        action={t("forget")}
        onConfirm={() => forget.mutate()}
        busy={forget.isPending}
        error={forget.error}
      />
    </div>
  );
}

function Outcome({ item }: { item: AssistantQuestion }) {
  const t = useTranslations("assistant");
  if (item.status === "waiting")
    return (
      <p role="status" className="animate-pulse text-muted">
        {t("waiting")}
      </p>
    );
  if (item.failure) return <p className="text-danger">{t(`failure.${item.failure}`)}</p>;
  const names = [...new Set(item.lookups.map(({ name }) => name))];
  return (
    <div className="grid gap-4 rounded-xl border border-line bg-surface p-5">
      <Answer text={item.answer} />
      {item.unsupported.length > 0 && (
        <p className="flex gap-2 text-sm">
          <TriangleAlert size={18} className="shrink-0 text-danger" aria-hidden="true" />
          <span>
            {t("unsupported")} <bdi>{item.unsupported.join(" · ")}</bdi>
          </span>
        </p>
      )}
      <p className="border-t border-line pt-3 text-sm text-muted">
        {names.length > 0
          ? `${t("sources")} ${names.map((name) => t(`lookup.${name}`)).join(", ")}`
          : t("noSources")}
      </p>
    </div>
  );
}
