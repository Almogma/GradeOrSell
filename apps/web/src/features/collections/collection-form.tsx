"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextAreaField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { collectionList } from "@/features/cards/queries";
import { api, unwrap, type Collection } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";

/** Creates a collection, or changes and deletes one. */
export function CollectionForm({
  collection,
  onDone,
}: {
  collection?: Collection;
  onDone: () => void;
}) {
  const t = useTranslations();
  const client = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const refresh = async () => {
    await client.invalidateQueries({ queryKey: collectionList.queryKey });
    onDone();
  };

  const save = useMutation({
    mutationFn: (body: { name: string; description: string }) =>
      unwrap(
        collection
          ? api.PUT("/api/v1/collections/{collection_id}", {
              params: { path: { collection_id: collection.id } },
              body,
            })
          : api.POST("/api/v1/collections", { body }),
      ),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.DELETE("/api/v1/collections/{collection_id}", {
          params: { path: { collection_id: id } },
        }),
      ),
    onSuccess: refresh,
  });

  if (collection && confirming) {
    return (
      <div className="grid gap-4">
        <p className="font-medium wrap-anywhere">
          {t("collections.deleteQuestion", { name: collection.name })}
        </p>
        <p className="text-sm text-muted">{t("collections.deleteBody")}</p>
        <ErrorNotice error={remove.error} />
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="secondary" autoFocus onClick={() => setConfirming(false)}>
            {t("common.cancel")}
          </Button>
          <Button
            variant="danger"
            busy={remove.isPending}
            onClick={() => remove.mutate(collection.id)}
          >
            {t("collections.delete")}
          </Button>
        </div>
      </div>
    );
  }

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save.mutate({
      name: String(form.get("name")),
      description: String(form.get("description")),
    });
  };
  const nameIsInvalid = save.error instanceof ApiError && save.error.fields.includes("name");

  return (
    <form onSubmit={onSubmit} className="grid gap-4">
      <ErrorNotice error={save.error} />
      <TextField
        label={t("collections.name")}
        name="name"
        defaultValue={collection?.name}
        maxLength={120}
        required
        autoComplete="off"
        error={nameIsInvalid ? t("fields.required") : undefined}
      />
      <TextAreaField
        label={
          <>
            {t("collections.description")}{" "}
            <span className="font-normal text-muted">({t("collections.optional")})</span>
          </>
        }
        name="description"
        defaultValue={collection?.description}
        maxLength={1000}
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button type="submit" busy={save.isPending}>
          {collection ? t("common.save") : t("collections.create")}
        </Button>
        {collection && (
          <Button variant="quiet" className="text-danger" onClick={() => setConfirming(true)}>
            {t("collections.delete")}
          </Button>
        )}
      </div>
    </form>
  );
}
