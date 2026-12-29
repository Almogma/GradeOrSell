"use client";

import {
  keepPreviousData,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { api, unwrap, type Plan } from "@/lib/api/client";
import { PlanForm } from "./plan-form";

const plansKey = ["plans"] as const;

const plans = queryOptions({
  queryKey: [...plansKey, "list"],
  queryFn: () => unwrap(api.GET("/api/v1/admin/plans")),
});

const accounts = (text: string) =>
  queryOptions({
    queryKey: [...plansKey, "accounts", text],
    queryFn: () => unwrap(api.GET("/api/v1/admin/accounts", { params: { query: { text } } })),
    placeholderData: keepPreviousData,
  });

/** What accounts may use, and which account has which plan. */
export function Plans() {
  const t = useTranslations("plans");
  const client = useQueryClient();
  const found = useQuery(plans);
  // Null adds a new plan. Undefined means that the dialog is closed.
  const [edited, setEdited] = useState<Plan | null | undefined>(undefined);
  const onDone = async () => {
    await client.invalidateQueries({ queryKey: plansKey });
    setEdited(undefined);
  };
  return (
    <Panel
      title={t("title")}
      note={t("intro")}
      actions={
        <Button variant="secondary" onClick={() => setEdited(null)}>
          {t("add")}
        </Button>
      }
    >
      {found.isPending && <Skeleton className="h-32" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {found.data.map((plan) => (
              <PlanCard key={plan.id} plan={plan} onEdit={() => setEdited(plan)} />
            ))}
          </ul>
          <Accounts plans={found.data} />
        </>
      )}
      <Dialog
        open={edited !== undefined}
        onOpenChange={(open) => !open && setEdited(undefined)}
        title={edited ? t("edit", { name: edited.name }) : t("add")}
      >
        <PlanForm plan={edited ?? null} onDone={onDone} />
      </Dialog>
    </Panel>
  );
}

function PlanCard({ plan, onEdit }: { plan: Plan; onEdit: () => void }) {
  const t = useTranslations("plans");
  const format = useFormatter();
  const limit = (value: number | null | undefined) =>
    typeof value === "number" ? format.number(value) : t("noLimit");
  const without = plan.without ?? [];
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex items-start justify-between gap-4">
        <h3 className="min-w-0 text-sm font-medium wrap-anywhere">
          <bdi>{plan.name}</bdi>
          {plan.is_default && (
            <span className="block text-xs font-normal text-muted">{t("default")}</span>
          )}
        </h3>
        <Button variant="quiet" onClick={onEdit}>
          {t("change")} <span className="sr-only">{plan.name}</span>
        </Button>
      </div>
      <dl className="mt-3 grid gap-1 text-sm">
        {(
          [
            ["mostCopies", plan.most_copies],
            ["mostPhotos", plan.most_photo_megabytes],
            ["mostQuestions", plan.questions_per_day],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4">
            <dt className="text-muted">{t(label)}</dt>
            <dd>{limit(value)}</dd>
          </div>
        ))}
      </dl>
      {without.length > 0 && (
        <p className="mt-3 text-sm text-muted">
          {t("notIncluded", {
            features: format.list(without.map((feature) => t(`feature_${feature}`))),
          })}
        </p>
      )}
    </li>
  );
}

function Accounts({ plans }: { plans: Plan[] }) {
  const t = useTranslations("plans");
  const client = useQueryClient();
  const [text, setText] = useState("");
  const found = useQuery(accounts(text));
  const assign = useMutation({
    mutationFn: ({ user_id, plan_id }: { user_id: string; plan_id: string | null }) =>
      unwrap(
        api.PUT("/api/v1/admin/accounts/{user_id}/plan", {
          params: { path: { user_id } },
          body: { plan_id },
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: plansKey }),
  });
  const shown = found.data?.items ?? [];
  const total = found.data?.total ?? 0;
  return (
    <div className="mt-5">
      <h3 className="mb-2 text-sm font-medium">{t("accounts")}</h3>
      <div className="mb-3 max-w-sm">
        <TextField
          label={t("find")}
          type="search"
          value={text}
          maxLength={100}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      <ErrorNotice error={found.error ?? assign.error} />
      {found.data && total === 0 && <p className="text-muted">{t("nobody")}</p>}
      {shown.length > 0 && (
        <ul className="divide-y divide-line rounded-lg border border-line">
          {shown.map((account) => (
            <li
              key={account.id}
              className="grid gap-3 px-3 py-2 sm:grid-cols-[minmax(0,1fr)_16rem] sm:items-center"
            >
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">
                  <bdi>{account.display_name}</bdi>
                </span>
                <span className="block truncate text-xs text-muted">
                  <bdi>{account.email}</bdi>
                </span>
              </span>
              <SelectField
                label={<span className="sr-only">{t("planOf", { email: account.email })}</span>}
                value={account.plan_id ?? ""}
                disabled={assign.isPending}
                onChange={(event) =>
                  assign.mutate({ user_id: account.id, plan_id: event.target.value || null })
                }
              >
                <option value="">{t("useDefault")}</option>
                {plans
                  .filter((plan) => !plan.is_default)
                  .map((plan) => (
                    <option key={plan.id} value={plan.id}>
                      {plan.name}
                    </option>
                  ))}
              </SelectField>
            </li>
          ))}
        </ul>
      )}
      {total > shown.length && (
        <p className="mt-2 text-sm text-muted">{t("shown", { shown: shown.length, total })}</p>
      )}
    </div>
  );
}
