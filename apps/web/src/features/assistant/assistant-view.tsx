"use client";

import { useQuery } from "@tanstack/react-query";
import { MessageSquareOff } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { cn } from "@/lib/cn";
import { AskForm } from "./ask-form";
import { assistant, useAsk } from "./queries";

const examples = ["strongest", "rising", "inspect", "budget"] as const;

export function AssistantView() {
  const t = useTranslations("assistant");
  const format = useFormatter();
  const found = useQuery(assistant);
  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} />
      <div
        className={cn(
          "grid grid-cols-[minmax(0,1fr)] items-start gap-4",
          Boolean(found.data?.conversations.length) && "xl:grid-cols-[minmax(0,1fr)_22rem]",
        )}
      >
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          <ErrorNotice error={found.error} onRetry={() => found.refetch()} />
          {found.isPending && <Skeleton className="h-40" />}
          {found.data &&
            (found.data.is_on ? (
              <>
                <div className="panel p-4">
                  <AskForm />
                </div>
                <Examples />
              </>
            ) : (
              <Empty icon={MessageSquareOff} title={t("off")}>
                {t("offNote")}
              </Empty>
            ))}
        </div>
        {found.data && found.data.conversations.length > 0 && (
          <Panel title={t("earlier")} flush>
            <ul className="divide-y divide-line border-t border-line">
              {found.data.conversations.map((item) => (
                <li key={item.id}>
                  <Link
                    href={`/assistant/${item.id}`}
                    className="block px-4 py-2.5 hover:bg-raised"
                  >
                    <span dir="auto" className="line-clamp-2 text-sm font-medium wrap-anywhere">
                      {item.first_question}
                    </span>
                    <span className="text-xs text-muted">
                      {format.dateTime(new Date(item.created_at), {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </div>
    </>
  );
}

function Examples() {
  const t = useTranslations("assistant");
  const ask = useAsk();
  return (
    <section>
      <h2 className="mb-2 text-sm font-medium">{t("examples")}</h2>
      <ErrorNotice error={ask.error} />
      <ul className="grid gap-2 sm:grid-cols-2">
        {examples.map((name) => (
          <li key={name}>
            <button
              type="button"
              disabled={ask.isPending}
              onClick={() => ask.mutate(t(`example.${name}`))}
              className="h-full min-h-control w-full rounded-lg border border-line bg-surface px-3 py-2.5 text-start text-sm transition-colors hover:border-control hover:bg-raised disabled:opacity-60"
            >
              {t(`example.${name}`)}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
