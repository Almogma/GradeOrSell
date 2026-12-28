"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextAreaField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { noFilters, toAddress } from "@/features/cards/filters";
import { useMoney } from "@/features/cards/describe";
import { collectionList, portfolio } from "@/features/cards/queries";
import { GameTiles } from "@/features/games/game-tiles";
import { Attention } from "@/features/portfolio/attention";
import { Dashboard } from "@/features/portfolio/dashboard";
import { FirstSteps } from "@/features/portfolio/first-steps";
import { PortfolioSummary } from "@/features/portfolio/summary";
import { SoldNote } from "@/features/selling/sold-note";
import { api, unwrap, type Collection, type Portfolio } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";

export function CollectionsView() {
  const t = useTranslations("collections");
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Collection | null>(null);
  const collections = useQuery(collectionList);
  const summary = useQuery(portfolio());
  const hasCollections = Boolean(collections.data?.length);

  return (
    <>
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <h1 className="label-type text-3xl">{t("overview")}</h1>
        {hasCollections && <ButtonLink href="/cards/new">{t("addCard")}</ButtonLink>}
      </div>

      {collections.isPending && (
        <div className={grid} aria-busy="true">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      )}
      {collections.isError && (
        <ErrorNotice error={collections.error} onRetry={() => void collections.refetch()} />
      )}
      {collections.data?.length === 0 && (
        <section className="max-w-lg rounded-xl border border-line bg-surface p-8">
          <h2 className="label-type text-xl">{t("emptyTitle")}</h2>
          <p className="mt-2 mb-6 text-muted">{t("emptyBody")}</p>
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/import">{t("importFile")}</ButtonLink>
            <Button variant="secondary" onClick={() => setCreating(true)}>
              {t("create")}
            </Button>
          </div>
        </section>
      )}
      {collections.data && collections.data.length > 0 && (
        <>
          {summary.data && summary.data.copies > 0 && <PortfolioSummary portfolio={summary.data} />}
          <SoldNote />
          {summary.data && <FirstSteps portfolio={summary.data} />}
          {summary.data && summary.data.copies > 0 && <Attention />}
          {summary.data && <GameTiles portfolio={summary.data} />}
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="label-type text-2xl">{t("title")}</h2>
            <Button variant="secondary" onClick={() => setCreating(true)}>
              <Plus size={18} aria-hidden="true" />
              {t("new")}
            </Button>
          </div>
          <ul className={grid}>
            {collections.data.map((collection) => (
              <CollectionTile
                key={collection.id}
                collection={collection}
                portfolio={summary.data}
                onEdit={() => setEditing(collection)}
              />
            ))}
          </ul>
          {summary.data && summary.data.priced > 0 && <Dashboard collections={collections.data} />}
        </>
      )}

      <Dialog open={creating} onOpenChange={setCreating} title={t("new")}>
        <CollectionForm onDone={() => setCreating(false)} />
      </Dialog>
      <Dialog
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={t("edit")}
      >
        {editing && <CollectionForm collection={editing} onDone={() => setEditing(null)} />}
      </Dialog>
    </>
  );
}

const grid = "grid gap-4 sm:grid-cols-2 xl:grid-cols-3";

/** Shaped like a grading holder: the label band carries the identity. */
function CollectionTile({
  collection,
  portfolio,
  onEdit,
}: {
  collection: Collection;
  portfolio: Portfolio | undefined;
  onEdit: () => void;
}) {
  const t = useTranslations("collections");
  const format = useFormatter();
  const money = useMoney();
  const part = portfolio?.by_collection.find(({ key }) => key === collection.id);
  const amount = money(part?.amount, portfolio?.currency);
  return (
    <li className="flex flex-col rounded-xl border border-line bg-surface p-2">
      <div className="flex items-start justify-between gap-2 rounded-md bg-raised py-1 ps-4 pe-1">
        <h3 className="label-type min-w-0 py-2 text-lg leading-snug break-words">
          <Link
            href={toAddress({ ...noFilters, collection: collection.id })}
            className="hover:underline"
          >
            <bdi>{collection.name}</bdi>
          </Link>
        </h3>
        <Button
          variant="quiet"
          className="size-11 shrink-0 px-0"
          onClick={onEdit}
          aria-label={t("editNamed", { name: collection.name })}
        >
          <Pencil size={17} aria-hidden="true" />
        </Button>
      </div>
      <p className="line-clamp-3 flex-1 px-4 pt-3 break-words whitespace-pre-line text-muted">
        <bdi>{collection.description}</bdi>
      </p>
      <p className="px-4 pt-6 font-semibold">
        {portfolio ? t("cardCount", { count: part?.copies ?? 0 }) : "\u00a0"}
      </p>
      {part && part.priced > 0 && amount && (
        <p className="px-4 pt-1 text-sm">{t("estimate", { amount, priced: part.priced })}</p>
      )}
      <p className="px-4 pt-1 pb-3 text-sm text-muted">
        {t("updated", {
          date: format.dateTime(new Date(collection.updated_at), { dateStyle: "medium" }),
        })}
      </p>
    </li>
  );
}

function CollectionForm({ collection, onDone }: { collection?: Collection; onDone: () => void }) {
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
      <div className="grid gap-5">
        <p className="font-semibold break-words">
          {t("collections.deleteQuestion", { name: collection.name })}
        </p>
        <p className="text-muted">{t("collections.deleteBody")}</p>
        <ErrorNotice error={remove.error} />
        <div className="flex flex-wrap justify-end gap-3">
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
    <form onSubmit={onSubmit} className="grid gap-5">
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
      <div className="flex flex-wrap items-center justify-between gap-3">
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
