"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp, PackageCheck, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Dialog } from "@/components/ui/dialog";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import {
  api,
  unwrap,
  type OwnResult,
  type Submission,
  type SubmissionInput,
} from "@/lib/api/client";
import { ownResults, submissionList } from "./queries";
import { statusTones } from "./steps";
import { SubmissionForm } from "./submission-form";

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
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        actions={
          <>
            <ButtonLink href="/submissions/import" variant="secondary">
              <FileUp size={16} aria-hidden="true" />
              {t("import")}
            </ButtonLink>
            <Button onClick={() => setCreating(true)}>
              <Plus size={16} aria-hidden="true" />
              {t("new")}
            </Button>
          </>
        }
      />
      {found.isPending && <Skeleton className="h-40" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data?.length === 0 && (
        <Empty icon={PackageCheck} title={t("empty")}>
          <Button onClick={() => setCreating(true)}>{t("create")}</Button>
        </Empty>
      )}
      {found.data && found.data.length > 0 && <Table submissions={found.data} />}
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

function Table({ submissions }: { submissions: Submission[] }) {
  const t = useTranslations("submissions");
  const money = useMoney();
  const none = <span className="text-muted">–</span>;
  return (
    <div className="panel">
      <table className="w-full text-sm">
        <caption className="sr-only">{t("title")}</caption>
        <thead>
          <tr className="bg-raised text-xs text-muted *:px-2 *:py-2 *:font-medium">
            <th scope="col" className="rounded-ss-xl ps-4! text-start">
              {t("name")}
            </th>
            <th scope="col" className="text-start">
              {t("status")}
            </th>
            <th scope="col" className="text-end max-md:hidden">
              {t("cost")}
            </th>
            <th scope="col" className="text-end max-sm:hidden">
              {t("expected")}
            </th>
            <th scope="col" className="text-end max-md:hidden">
              {t("actual")}
            </th>
            <th scope="col" className="rounded-se-xl pe-4! text-end max-md:hidden">
              {t("tens")}
            </th>
          </tr>
        </thead>
        <tbody>
          {submissions.map(({ id, name, company, status, currency, totals }) => (
            <tr
              key={id}
              className="relative border-t border-line transition-colors *:px-2 *:py-2.5 hover:bg-raised"
            >
              <th scope="row" className="ps-4! text-start font-normal">
                <Link
                  href={`/submissions/${id}`}
                  className="font-medium wrap-anywhere after:absolute after:inset-0"
                >
                  <bdi>{name}</bdi>
                </Link>
                <span className="block text-xs text-muted">
                  <bdi>{company}</bdi> · {t("cards", { count: totals.cards })}
                </span>
              </th>
              <td>
                <Badge tone={statusTones[status]}>{t(`status_${status}`)}</Badge>
              </td>
              <td className="text-end max-md:hidden">{money(totals.cost, currency) ?? none}</td>
              <td className="text-end max-sm:hidden">
                {totals.expected_gain ? (
                  <Delta amount={Number(totals.expected_gain)} currency={currency} />
                ) : (
                  none
                )}
              </td>
              <td className="text-end max-md:hidden">
                {totals.actual_gain ? (
                  <Delta amount={Number(totals.actual_gain)} currency={currency} />
                ) : (
                  none
                )}
              </td>
              <td className="pe-4! text-end max-md:hidden">
                {totals.graded > 0
                  ? t("share", { tens: totals.tens, graded: totals.graded })
                  : none}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const SHOWN = 10;

function OwnResults({ results }: { results: OwnResult[] }) {
  const t = useTranslations("submissions");
  return (
    <Panel title={t("ownTitle")} note={t("ownIntro")} className="mt-4">
      <div className="grid gap-x-8 gap-y-4 md:grid-cols-3">
        {(["game", "set", "rarity"] as const).map((by) => {
          const rows = results.filter((item) => item.by === by).slice(0, SHOWN);
          return (
            rows.length > 0 && (
              <table key={by} className="w-full self-start text-sm">
                <caption className="pb-1.5 text-start text-xs font-medium text-muted">
                  {t(`by_${by}`)}
                </caption>
                <tbody>
                  {rows.map(({ company, name, graded, tens }) => (
                    <tr key={`${company}/${name}`} className="border-t border-line align-top">
                      <th scope="row" className="py-1.5 pe-3 text-start font-normal wrap-anywhere">
                        <bdi>{name}</bdi>{" "}
                        <span className="text-muted">
                          <bdi>{company}</bdi>
                        </span>
                      </th>
                      <td className="py-1.5 text-end font-semibold whitespace-nowrap">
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
    </Panel>
  );
}
