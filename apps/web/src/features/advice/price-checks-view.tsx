"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import { soldSearchUrl } from "@/features/cards/ebay";
import { cardsKey } from "@/features/cards/queries";
import { SaleForm } from "@/features/cards/sale-form";
import { ProgressNote } from "@/features/graded-sales/progress-note";
import { api, unwrap, type PriceTask, type PriceVerdict } from "@/lib/api/client";
import { CostsForm } from "./costs-form";
import { priceChecks, usualCosts } from "./queries";
import { UsualCostsButton } from "./usual-costs-button";

const RANGES = [2, 4, 10] as const;
/** What the user did with a card, so that it can be taken back or looked at. */
type Done = { card: string; name: string; verdict: PriceVerdict | "recorded"; check?: string };

/** One card at a time: look up what its top grade sells for, answer, and go on. */
export function PriceChecksView() {
  const t = useTranslations("priceChecks");
  const [range, setRange] = useState<number | null>(4);
  const [skipped, setSkipped] = useState(0);
  const [done, setDone] = useState<Done | null>(null);
  const found = useQuery(priceChecks(range, skipped));
  const costs = useQuery(usualCosts);
  const client = useQueryClient();
  const takeBack = useMutation({
    mutationFn: (check_id: string) =>
      unwrap(api.DELETE("/api/v1/price-checks/{check_id}", { params: { path: { check_id } } })),
    onSuccess: async () => {
      setSkipped(0);
      setDone(null);
      await client.invalidateQueries({ queryKey: [...cardsKey, "price-checks"] });
    },
  });

  if (found.data?.needs_costs && costs.data) {
    return (
      <>
        <Heading />
        <ProgressNote />
        <section className="max-w-xl rounded-xl border border-line bg-surface p-5">
          <CostsForm costs={costs.data} onDone={() => undefined} />
        </section>
      </>
    );
  }
  const [current, ...next] = found.data?.items ?? [];
  return (
    <>
      <Heading />
      <ProgressNote />
      <div className="mb-5 flex max-w-3xl flex-wrap items-end justify-between gap-4">
        <div className="min-w-0 flex-1 basis-60 sm:max-w-xs">
          <SelectField
            label={t("range")}
            value={range ?? ""}
            onChange={(event) => {
              setRange(Number(event.target.value) || null);
              setSkipped(0);
            }}
          >
            {RANGES.map((times) => (
              <option key={times} value={times}>
                {t("upTo", { times })}
              </option>
            ))}
            <option value="">{t("any")}</option>
          </SelectField>
        </div>
        <UsualCostsButton />
      </div>
      {found.isPending && <Skeleton className="h-80 max-w-3xl" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      <div className="max-w-3xl">
        <div role="status" className="mb-4 grid gap-2">
          {found.data && (
            <p className="text-sm text-muted">
              {t("progress", { left: found.data.total, answered: found.data.answered })}
            </p>
          )}
          {done && (
            <p className="flex flex-wrap items-center gap-x-3 rounded-md border border-line bg-surface px-4 py-1 text-sm">
              <span className="min-w-0 flex-1 py-2 break-words">
                {t.rich(`done_${done.verdict}`, { name: () => <bdi>{done.name}</bdi> })}
              </span>
              {done.check ? (
                <Button
                  variant="quiet"
                  busy={takeBack.isPending}
                  onClick={() => done.check && takeBack.mutate(done.check)}
                >
                  {t("undo")}
                </Button>
              ) : (
                <ButtonLink variant="quiet" href={`/cards/${done.card}`}>
                  {t("open")}
                </ButtonLink>
              )}
            </p>
          )}
        </div>
        <ErrorNotice error={takeBack.error} />
        {current && (
          <TaskCard
            key={current.opportunity.card.id}
            task={current}
            canSkip={next.length > 0}
            onSkip={() => {
              setSkipped(skipped + 1);
              setDone(null);
            }}
            onDone={setDone}
          />
        )}
        {found.data && !current && (
          <div className="flex flex-wrap items-center gap-4 rounded-xl border border-line bg-surface p-5">
            <p className="min-w-0 flex-1">{t(skipped > 0 ? "onlySkipped" : "empty")}</p>
            {skipped > 0 && (
              <Button variant="secondary" onClick={() => setSkipped(0)}>
                {t("again")}
              </Button>
            )}
          </div>
        )}
        {next.length > 0 && (
          <section aria-labelledby="next-title" className="mt-8">
            <h2 id="next-title" className="mb-3 font-semibold">
              {t("next")}
            </h2>
            <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {next.map((task) => (
                <li key={task.opportunity.card.id}>
                  <Link
                    href={`/cards/${task.opportunity.card.id}`}
                    className="block px-5 py-3 hover:bg-raised"
                  >
                    <CardLine card={task.opportunity.card} />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}

function Heading() {
  const t = useTranslations("priceChecks");
  return (
    <div className="mb-6 max-w-2xl">
      <h1 className="label-type text-3xl">{t("title")}</h1>
      <p className="mt-2 text-muted">{t("intro")}</p>
    </div>
  );
}

function TaskCard({
  task,
  canSkip,
  onSkip,
  onDone,
}: {
  task: PriceTask;
  canSkip: boolean;
  onSkip: () => void;
  onDone: (done: Done) => void;
}) {
  const t = useTranslations("priceChecks");
  const format = useFormatter();
  const money = useMoney();
  const client = useQueryClient();
  const [recording, setRecording] = useState(false);
  const { opportunity, company, grade } = task;
  const owned = opportunity.card;
  const { currency, raw_value } = opportunity.result;
  const label = `${company} ${grade}`;
  const finish = (verdict: Done["verdict"], check?: string) =>
    onDone({ card: owned.id, name: owned.card.name, verdict, ...(check && { check }) });
  const answer = useMutation({
    mutationFn: (verdict: PriceVerdict) =>
      unwrap(
        api.POST("/api/v1/cards/{card_id}/price-checks", {
          params: { path: { card_id: owned.id } },
          body: { verdict },
        }),
      ),
    onSuccess: async ({ id }, verdict) => {
      finish(verdict, id);
      await client.invalidateQueries({ queryKey: [...cardsKey, "price-checks"] });
    },
  });
  const verdictButton = (verdict: PriceVerdict) => (
    <Button
      variant="secondary"
      busy={answer.isPending && answer.variables === verdict}
      onClick={() => !answer.isPending && answer.mutate(verdict)}
    >
      {t(verdict)}
    </Button>
  );
  return (
    <section
      aria-label={owned.card.name}
      className="grid gap-5 rounded-xl border border-line bg-surface p-5"
    >
      <Link href={`/cards/${owned.id}`} className="hover:underline">
        <CardLine card={owned} />
      </Link>
      <div>
        <p className="text-muted">{t.rich("question", { grade: () => <bdi>{label}</bdi> })}</p>
        <p className="mt-1 text-3xl font-semibold">
          <bdi>{money(task.needed, currency)}</bdi>
        </p>
        <p className="mt-2 text-sm text-muted">
          {t.rich("compared", {
            amount: () => <bdi>{money(raw_value, currency)}</bdi>,
            times: () => (
              <bdi>{format.number(Number(task.times), { maximumFractionDigits: 2 })}</bdi>
            ),
          })}
          {task.level && <> {t("level", { level: task.level })}</>}
        </p>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap">
        <a
          href={soldSearchUrl(owned.card, { company, grade })}
          target="_blank"
          rel="noreferrer"
          className="col-span-2 inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-action px-4 text-sm font-semibold text-on-action hover:bg-action-hover"
        >
          {t("look")}
          <ExternalLink size={16} aria-hidden="true" />
        </a>
        <Button variant="secondary" className="col-span-2" onClick={() => setRecording(true)}>
          {t("record")}
        </Button>
        {verdictButton("sells_for_less")}
        {verdictButton("nothing_sold")}
        {canSkip && (
          <Button variant="quiet" className="col-span-2" onClick={onSkip}>
            {t("later")}
          </Button>
        )}
      </div>
      <ErrorNotice error={answer.error} />
      <Dialog open={recording} onOpenChange={setRecording} title={t("record")}>
        <SaleForm
          cardId={owned.id}
          card={owned.card}
          start={{ currency: "USD", grade: { company, grade }, marketplace: "eBay", rows: 3 }}
          onDone={() => finish("recorded")}
        />
      </Dialog>
    </section>
  );
}
