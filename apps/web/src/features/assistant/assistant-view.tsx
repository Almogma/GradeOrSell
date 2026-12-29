"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { AskForm } from "./ask-form";
import { assistant, useAsk } from "./queries";

const examples = ["strongest", "rising", "inspect", "budget"] as const;

export function AssistantView() {
  const t = useTranslations("assistant");
  const format = useFormatter();
  const found = useQuery(assistant);
  return (
    <div className="grid max-w-3xl gap-8">
      <div>
        <h1 className="font-semibold text-3xl">{t("title")}</h1>
        <p className="mt-2 text-muted">{t("intro")}</p>
      </div>
      <ErrorNotice error={found.error} onRetry={() => found.refetch()} />
      {found.isPending && <Skeleton className="h-40" />}
      {found.data &&
        (found.data.is_on ? (
          <>
            <AskForm />
            <Examples />
          </>
        ) : (
          <section className="panel p-5">
            <h2 className="font-semibold text-lg">{t("off")}</h2>
            <p className="mt-2">{t("offNote")}</p>
          </section>
        ))}
      {found.data && found.data.conversations.length > 0 && (
        <section>
          <h2 className="font-semibold mb-3 text-lg">{t("earlier")}</h2>
          <ul className="divide-y divide-line panel">
            {found.data.conversations.map((item) => (
              <li key={item.id}>
                <Link href={`/assistant/${item.id}`} className="block px-4 py-3 hover:bg-raised">
                  <span dir="auto" className="line-clamp-2 font-semibold break-words">
                    {item.first_question}
                  </span>
                  <span className="text-sm text-muted">
                    {format.dateTime(new Date(item.created_at), {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Examples() {
  const t = useTranslations("assistant");
  const ask = useAsk();
  return (
    <section>
      <h2 className="font-semibold mb-3 text-lg">{t("examples")}</h2>
      <ErrorNotice error={ask.error} />
      <ul className="grid gap-2 sm:grid-cols-2">
        {examples.map((name) => (
          <li key={name}>
            <button
              type="button"
              disabled={ask.isPending}
              onClick={() => ask.mutate(t(`example.${name}`))}
              className="h-full min-h-control w-full rounded-xl border border-control bg-surface px-4 py-3 text-start hover:border-action disabled:opacity-60"
            >
              {t(`example.${name}`)}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
