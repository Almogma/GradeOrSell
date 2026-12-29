"use client";

import { Pencil, Plus } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Meter } from "@/components/ui/meter";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import { noFilters, toAddress } from "@/features/cards/filters";
import type { Collection, Portfolio } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { CollectionForm } from "./collection-form";

const head = "px-2 py-1.5 text-xs font-medium text-muted first:ps-4 last:pe-4";
const cell = "px-2 py-1 first:ps-4 last:pe-4";

/** The user's own binders and lists, with what each one holds and is worth. */
export function CollectionsPanel({
  collections,
  portfolio,
  className,
}: {
  collections: Collection[];
  portfolio: Portfolio | undefined;
  className?: string;
}) {
  const t = useTranslations("collections");
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Collection | null>(null);
  return (
    <Panel
      title={t("title")}
      flush
      className={cn(className)}
      actions={
        <Button variant="quiet" onClick={() => setCreating(true)}>
          <Plus size={15} aria-hidden="true" />
          {t("new")}
        </Button>
      }
    >
      <table className="w-full border-t border-line text-sm">
        <caption className="sr-only">{t("title")}</caption>
        <thead className="bg-raised/50">
          <tr>
            <th scope="col" className={cn(head, "text-start")}>
              {t("name")}
            </th>
            <th scope="col" className={cn(head, "text-end")}>
              {t("items")}
            </th>
            <th scope="col" className={cn(head, "text-end")}>
              {t("value")}
            </th>
            <th scope="col" className={cn(head, "w-28 text-end max-sm:hidden")}>
              {t("share")}
            </th>
            <th scope="col" className={cn(head, "text-end max-sm:hidden")}>
              {t("changed")}
            </th>
            <th scope="col" className={cn(head, "w-12")}>
              <span className="sr-only">{t("edit")}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {collections.map((collection) => (
            <Row
              key={collection.id}
              collection={collection}
              portfolio={portfolio}
              onEdit={() => setEditing(collection)}
            />
          ))}
        </tbody>
      </table>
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
    </Panel>
  );
}

function Row({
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
  const total = Number(portfolio?.estimate_total ?? 0);
  const share = part && total > 0 ? Number(part.amount) / total : 0;
  const isPriced = part && part.priced > 0;
  return (
    <tr className="border-t border-line hover:bg-raised/40">
      <th scope="row" className={cn(cell, "max-w-0 py-2 text-start font-normal")}>
        <h3 className="font-medium wrap-anywhere">
          <Link
            href={toAddress({ ...noFilters, collection: collection.id })}
            className="hover:underline"
          >
            <bdi>{collection.name}</bdi>
          </Link>
        </h3>
        {collection.description && (
          <p className="truncate text-xs text-muted" title={collection.description}>
            <bdi>{collection.description}</bdi>
          </p>
        )}
      </th>
      <td className={cn(cell, "text-end")}>{portfolio && format.number(part?.copies ?? 0)}</td>
      <td className={cn(cell, "text-end font-medium")}>
        {isPriced ? (
          <bdi title={t("pricedOf", { priced: part.priced, copies: part.copies })}>
            {money(part.amount, portfolio?.currency)}
          </bdi>
        ) : (
          <span className="font-normal text-muted">–</span>
        )}
      </td>
      <td className={cn(cell, "text-end max-sm:hidden")}>
        {isPriced && (
          <>
            <span className="text-xs text-muted">
              {format.number(share, { style: "percent", maximumFractionDigits: 1 })}
            </span>
            <Meter share={share} className="mt-0.5 h-1" />
          </>
        )}
      </td>
      <td className={cn(cell, "text-end whitespace-nowrap text-muted max-sm:hidden")}>
        {format.dateTime(new Date(collection.updated_at), { dateStyle: "medium" })}
      </td>
      <td className={cn(cell, "ps-0")}>
        <Button
          variant="quiet"
          size="icon"
          className="size-8 pointer-coarse:size-control"
          onClick={onEdit}
          aria-label={t("editNamed", { name: collection.name })}
        >
          <Pencil size={15} aria-hidden="true" />
        </Button>
      </td>
    </tr>
  );
}
