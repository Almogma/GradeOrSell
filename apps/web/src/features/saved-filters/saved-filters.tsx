"use client";

import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap, type SavedFilter } from "@/lib/api/client";
import { cn } from "@/lib/cn";

const savedFilters = queryOptions({
  queryKey: ["saved-filters"],
  queryFn: () => unwrap(api.GET("/api/v1/saved-filters")),
});

/** The part of an address that holds the filters. Two equal filters give the same text. */
export const queryOf = (address: string) => address.split("?")[1] ?? "";

/** Filters with a name of their own, to come back to with one click. */
export function SavedFilters({
  list,
  current,
  onOpen,
}: {
  list: SavedFilter["list"];
  /** The filters as they are now. Empty when there are none. */
  current: string;
  onOpen: (query: string) => void;
}) {
  const t = useTranslations("savedFilters");
  const client = useQueryClient();
  const [naming, setNaming] = useState(false);
  const saved = useQuery(savedFilters);
  const refresh = () => client.invalidateQueries({ queryKey: savedFilters.queryKey });
  const save = useMutation({
    mutationFn: (name: string) =>
      unwrap(api.POST("/api/v1/saved-filters", { body: { list, name, query: current } })),
    onSuccess: async () => {
      await refresh();
      setNaming(false);
    },
  });
  const remove = useMutation({
    mutationFn: (filter_id: string) =>
      unwrap(api.DELETE("/api/v1/saved-filters/{filter_id}", { params: { path: { filter_id } } })),
    onSuccess: refresh,
  });
  const shown = saved.data?.filter((item) => item.list === list) ?? [];
  const canSave = current !== "" && saved.data && !shown.some(({ query }) => query === current);
  if (shown.length === 0 && !canSave) return null;

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    save.mutate(String(new FormData(event.currentTarget).get("name")));
  };
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {shown.length > 0 && (
        <ul aria-label={t("title")} className="contents">
          {shown.map(({ id, name, query }) => (
            <li
              key={id}
              className={cn(
                "flex max-w-full items-center rounded-md border bg-surface text-xs",
                query === current
                  ? "border-action bg-action-soft text-action"
                  : "border-line hover:border-control",
              )}
            >
              <button
                type="button"
                aria-pressed={query === current}
                onClick={() => onOpen(query)}
                className="min-h-7 min-w-0 truncate ps-2.5 font-medium pointer-coarse:min-h-control"
              >
                <bdi>{name}</bdi>
              </button>
              <button
                type="button"
                aria-label={t("delete", { name })}
                onClick={() => remove.mutate(id)}
                className="grid size-7 shrink-0 place-items-center text-muted hover:text-ink pointer-coarse:size-control"
              >
                <X size={13} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {canSave && (
        <Button
          variant="quiet"
          className="min-h-7 px-2 text-xs pointer-coarse:min-h-control"
          onClick={() => setNaming(true)}
        >
          <Bookmark size={14} aria-hidden="true" />
          {t("save")}
        </Button>
      )}
      <ErrorNotice error={remove.error} />
      <Dialog
        open={naming}
        onOpenChange={(open) => {
          setNaming(open);
          save.reset();
        }}
        title={t("save")}
      >
        <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
          <TextField label={t("name")} name="name" maxLength={60} required autoFocus />
          <ErrorNotice error={save.error} />
          <Button type="submit" busy={save.isPending}>
            {t("confirm")}
          </Button>
        </form>
      </Dialog>
    </div>
  );
}
