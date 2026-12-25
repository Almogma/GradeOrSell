"use client";

import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { CheckField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap, type Plan, type PlanInput } from "@/lib/api/client";

const features = ["assistant", "photos", "messages"] as const;

/** Changes a plan, or adds one. */
export function PlanForm({
  plan,
  onDone,
}: {
  plan: Plan | null;
  onDone: () => void | Promise<void>;
}) {
  const t = useTranslations();
  const path = plan && { path: { plan_id: plan.id } };
  const save = useMutation({
    mutationFn: (body: PlanInput) =>
      path
        ? unwrap(api.PUT("/api/v1/admin/plans/{plan_id}", { params: path, body }))
        : unwrap(api.POST("/api/v1/admin/plans", { body })),
    onSuccess: onDone,
  });
  const remove = useMutation({
    mutationFn: (plan_id: string) =>
      unwrap(api.DELETE("/api/v1/admin/plans/{plan_id}", { params: { path: { plan_id } } })),
    onSuccess: onDone,
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const limit = (name: string) => {
      const text = String(form.get(name)).trim();
      return text === "" ? null : Number(text);
    };
    save.mutate({
      name: String(form.get("name")),
      most_copies: limit("most_copies"),
      most_photo_megabytes: limit("most_photo_megabytes"),
      questions_per_day: limit("questions_per_day"),
      without: features.filter((feature) => !form.has(feature)),
    });
  };
  const limits = [
    ["most_copies", t("plans.mostCopies"), plan?.most_copies],
    ["most_photo_megabytes", t("plans.mostPhotos"), plan?.most_photo_megabytes],
    ["questions_per_day", t("plans.mostQuestions"), plan?.questions_per_day],
  ] as const;
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <TextField
        label={t("plans.name")}
        name="name"
        maxLength={60}
        required
        defaultValue={plan?.name}
      />
      {limits.map(([name, label, value]) => (
        <TextField
          key={name}
          label={label}
          hint={t("plans.emptyIsNoLimit")}
          name={name}
          type="number"
          min={0}
          max={2_000_000_000}
          step={1}
          defaultValue={value ?? ""}
          dir="ltr"
        />
      ))}
      <fieldset>
        <legend className="text-sm font-semibold">{t("plans.included")}</legend>
        {features.map((feature) => (
          <CheckField
            key={feature}
            label={t(`plans.feature_${feature}`)}
            name={feature}
            defaultChecked={!plan?.without?.includes(feature)}
          />
        ))}
      </fieldset>
      <ErrorNotice error={save.error ?? remove.error} />
      <Button type="submit" busy={save.isPending}>
        {t("common.save")}
      </Button>
      {plan && !plan.is_default && (
        <Button variant="danger" busy={remove.isPending} onClick={() => remove.mutate(plan.id)}>
          {t("plans.remove")}
        </Button>
      )}
    </form>
  );
}
