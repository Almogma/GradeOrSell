"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type OwnResult, type SubmissionInput } from "@/lib/api/client";
import { ownResults, submissionList } from "./queries";
import { SubmissionForm } from "./submission-form";
import { Totals } from "./totals";

export function SubmissionsView({ defaultCurrency }: { defaultCurrency: string }) {
  const t = useTranslations("submissions");
  const router = useRouter();
  const client = useQueryClient();
  const [creating, setCreating] = useState(false);
  const found = useQuery(submissionList);
  const own = useQuery(ownResults);
  const create = useMutation({
    mutationFn: (body: SubmissionInput) => unwrap(api.POST("/api/v1/submissions", { body })),
    onSuccess: async ({ submission }) => {
      router.push(`/submissions/${submission.id}`);
      await client.invalidateQueries({ queryKey: submissionList.queryKey });
    },
  });
  return (
    <>
      <div className="mb-8 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl min-w-0">
          <h1 className="label-type text-3xl">{t("title")}</h1>
          <p className="mt-2 text-muted">{t("intro")}</p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <Plus size={18} aria-hidden="true" />
          {t("new")}
        </Button>
      </div>
      {found.isPending && <Skeleton className="h-40" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data?.length === 0 && <p className="text-muted">{t("empty")}</p>}
      <ul className="grid max-w-3xl gap-4">
        {found.data?.map((submission) => (
          <li key={submission.id} className="rounded-xl border border-line bg-surface p-5">
            <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <h2 className="min-w-0 text-lg font-semibold break-words">
                <Link href={`/submissions/${submission.id}`} className="hover:underline">
                  <bdi>{submission.name}</bdi>
                </Link>
              </h2>
              <p className="text-sm text-muted">
                <bdi>{submission.company}</bdi> · {t(`status_${submission.status}`)} ·{" "}
                {t("cards", { count: submission.totals.cards })}
              </p>
            </div>
            <Totals submission={submission} />
          </li>
        ))}
      </ul>
      {own.data && own.data.length > 0 && <OwnResults results={own.data} />}
      <Dialog open={creating} onOpenChange={setCreating} title={t("new")}>
        <SubmissionForm
          defaultCurrency={defaultCurrency}
          onSubmit={(value) => create.mutate(value)}
          busy={create.isPending}
          error={create.error}
        />
      </Dialog>
    </>
  );
}

const SHOWN = 10;

function OwnResults({ results }: { results: OwnResult[] }) {
  const t = useTranslations("submissions");
  return (
    <section aria-labelledby="own-title" className="mt-10 max-w-3xl">
      <h2 id="own-title" className="text-lg font-semibold">
        {t("ownTitle")}
      </h2>
      <p className="mt-1 mb-4 text-sm text-muted">{t("ownIntro")}</p>
      <div className="grid gap-6 sm:grid-cols-3">
        {(["game", "set", "rarity"] as const).map((by) => {
          const rows = results.filter((item) => item.by === by).slice(0, SHOWN);
          return (
            rows.length > 0 && (
              <table key={by} className="w-full self-start text-sm">
                <caption className="pb-1 text-start font-semibold">{t(`by_${by}`)}</caption>
                <tbody>
                  {rows.map(({ company, name, graded, tens }) => (
                    <tr key={`${company}/${name}`} className="border-t border-line align-top">
                      <th scope="row" className="py-2 pe-3 text-start font-normal break-words">
                        <bdi>{name}</bdi>{" "}
                        <span className="text-muted">
                          <bdi>{company}</bdi>
                        </span>
                      </th>
                      <td className="py-2 text-end font-semibold whitespace-nowrap">
                        {t("share", { tens, graded })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          );
        })}
      </div>
    </section>
  );
}
