"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Download, FileUp, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type Card } from "@/lib/api/client";
import { printing, setLabel, useCopyState, useLanguageName, useMoney } from "./describe";
import {
  isFiltered,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  priceStates,
  sorts,
  states,
  toAddress,
  type CardFilters,
} from "./filters";
import { languages } from "./options";
import { cardPage, cardsKey, collectionList, gameList } from "./queries";

export function CardsView() {
  const t = useTranslations("cards");
  const router = useRouter();
  const filters = parseFilters(useSearchParams());
  const cards = useQuery(cardPage(filters));
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());

  const show = (change: Partial<CardFilters>) => {
    // A hidden selection could be removed by accident.
    setSelected(new Set());
    router.replace(toAddress({ ...filters, page: 1, ...change }), { scroll: "page" in change });
  };
  const total = cards.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const isEmpty = cards.data !== undefined && total === 0 && !isFiltered(filters);

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="label-type text-3xl">{t("title")}</h1>
        <div className="flex flex-wrap gap-3">
          {total > 0 && (
            <a
              href="/api/v1/cards/export"
              download
              className="inline-flex min-h-11 items-center gap-2 rounded-md px-3 text-sm font-semibold text-muted hover:bg-raised hover:text-ink"
            >
              <Download size={18} aria-hidden="true" />
              {t("export")}
            </a>
          )}
          <ButtonLink href="/import" variant="secondary">
            <FileUp size={18} aria-hidden="true" />
            {t("import")}
          </ButtonLink>
          <ButtonLink href="/cards/new">
            <Plus size={18} aria-hidden="true" />
            {t("add")}
          </ButtonLink>
        </div>
      </div>

      {isEmpty ? (
        <section className="max-w-lg rounded-xl border border-line bg-surface p-8">
          <h2 className="label-type text-xl">{t("emptyTitle")}</h2>
          <p className="mt-2 text-muted">{t("emptyBody")}</p>
        </section>
      ) : (
        <>
          <Filters key={filters.q} filters={filters} onChange={show} />
          {cards.isPending && <Skeleton className="h-96" />}
          {cards.isError && (
            <ErrorNotice error={cards.error} onRetry={() => void cards.refetch()} />
          )}
          {cards.data && total === 0 && (
            <div className="flex flex-wrap items-center gap-4 py-8">
              <p className="text-muted">{t("noMatch")}</p>
              <Button variant="secondary" onClick={() => show(noFilters)}>
                {t("clear")}
              </Button>
            </div>
          )}
          {cards.data && total > 0 && (
            <>
              {selected.size > 0 ? (
                <BulkActions selected={selected} onDone={() => setSelected(new Set())} />
              ) : (
                <p className="mb-3 flex min-h-11 items-center text-sm text-muted" role="status">
                  {t("count", { count: total })}
                </p>
              )}
              <CardList cards={cards.data.items} selected={selected} onSelect={setSelected} />
              {pages > 1 && (
                <nav
                  aria-label={t("page", { page: filters.page, pages })}
                  className="mt-5 flex items-center justify-center gap-4"
                >
                  <Button
                    variant="secondary"
                    disabled={filters.page <= 1}
                    onClick={() => show({ page: filters.page - 1 })}
                  >
                    <ChevronLeft size={18} className="rtl:-scale-x-100" aria-hidden="true" />
                    {t("previous")}
                  </Button>
                  <span className="text-sm">{t("page", { page: filters.page, pages })}</span>
                  <Button
                    variant="secondary"
                    disabled={filters.page >= pages}
                    onClick={() => show({ page: filters.page + 1 })}
                  >
                    {t("next")}
                    <ChevronRight size={18} className="rtl:-scale-x-100" aria-hidden="true" />
                  </Button>
                </nav>
              )}
            </>
          )}
        </>
      )}
    </>
  );
}

function Filters({
  filters,
  onChange,
}: {
  filters: CardFilters;
  onChange: (change: Partial<CardFilters>) => void;
}) {
  const t = useTranslations("cards");
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const languageName = useLanguageName();
  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onChange({ q: String(new FormData(event.currentTarget).get("q")).trim() });
  };
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-6">
      <form onSubmit={search} role="search" className="col-span-2">
        <TextField
          label={t("search")}
          name="q"
          type="search"
          defaultValue={filters.q}
          placeholder={t("searchHint")}
          maxLength={100}
          enterKeyHint="search"
        />
      </form>
      <SelectField
        label={t("state")}
        value={filters.state}
        onChange={(event) => onChange({ state: event.target.value as CardFilters["state"] })}
      >
        <option value="">{t("allStates")}</option>
        {states.map((state) => (
          <option key={state} value={state}>
            {t(state)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("collection")}
        value={filters.collection}
        onChange={(event) => onChange({ collection: event.target.value })}
      >
        <option value="">{t("allCollections")}</option>
        {collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("game")}
        value={filters.game}
        onChange={(event) => onChange({ game: event.target.value })}
      >
        <option value="">{t("allGames")}</option>
        {games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("language")}
        value={filters.language}
        onChange={(event) => onChange({ language: event.target.value as CardFilters["language"] })}
      >
        <option value="">{t("allLanguages")}</option>
        {languages.map((code) => (
          <option key={code} value={code}>
            {languageName(code)}
          </option>
        ))}
      </SelectField>
      <div className="lg:col-start-5">
        <SelectField
          label={t("estimate")}
          value={filters.price}
          onChange={(event) => onChange({ price: event.target.value as CardFilters["price"] })}
        >
          <option value="">{t("allStates")}</option>
          {priceStates.map((state) => (
            <option key={state} value={state}>
              {t(`price_${state}`)}
            </option>
          ))}
        </SelectField>
      </div>
      <div>
        <SelectField
          label={t("sort")}
          value={filters.sort}
          onChange={(event) => onChange({ sort: event.target.value as CardFilters["sort"] })}
        >
          {sorts.map((sort) => (
            <option key={sort} value={sort}>
              {t(`sort_${sort}`)}
            </option>
          ))}
        </SelectField>
      </div>
    </div>
  );
}

function CardList({
  cards,
  selected,
  onSelect,
}: {
  cards: Card[];
  selected: ReadonlySet<string>;
  onSelect: (ids: ReadonlySet<string>) => void;
}) {
  const t = useTranslations("cards");
  const languageName = useLanguageName();
  const copyState = useCopyState();
  const money = useMoney();
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (!next.delete(id)) next.add(id);
    onSelect(next);
  };
  const allSelected = cards.every((card) => selected.has(card.id));

  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <label className="flex min-h-11 items-center gap-3 border-b border-line bg-raised px-4 text-sm text-muted">
        <input
          type="checkbox"
          className="size-5 accent-action"
          checked={allSelected}
          onChange={() => onSelect(new Set(allSelected ? [] : cards.map((card) => card.id)))}
        />
        {t("selectAll")}
      </label>
      <ul className="divide-y divide-line">
        {cards.map((item) => {
          const { card, copy_info: copy } = item;
          return (
            <li key={item.id} className="flex items-stretch hover:bg-raised">
              <label className="grid shrink-0 place-items-center ps-4 pe-3">
                <span className="sr-only">{t("select", { name: card.name })}</span>
                <input
                  type="checkbox"
                  className="size-5 accent-action"
                  checked={selected.has(item.id)}
                  onChange={() => toggle(item.id)}
                />
              </label>
              <Link
                href={`/cards/${item.id}`}
                className="grid min-w-0 flex-1 gap-x-4 gap-y-0.5 py-3 pe-4 sm:grid-cols-[minmax(0,5fr)_minmax(0,3fr)_minmax(0,2fr)] sm:items-center"
              >
                <span className="min-w-0">
                  <bdi className="font-semibold break-words">{card.name}</bdi>{" "}
                  <bdi className="text-sm text-muted">{card.number}</bdi>
                  <span className="block text-sm break-words text-muted">
                    <bdi>{[printing(card), card.rarity].filter(Boolean).join(" · ")}</bdi>
                  </span>
                </span>
                <span className="min-w-0 text-sm text-muted">
                  <span className="block truncate">
                    <bdi>{setLabel(card)}</bdi>
                  </span>
                  {languageName(card.language)} · <bdi>{item.collection_name}</bdi>
                </span>
                <span className="flex flex-wrap justify-between gap-x-3 text-sm sm:block sm:text-end">
                  <bdi>{copyState(item)}</bdi>
                  {item.estimate && (
                    <span className="font-semibold sm:block">
                      <span className="sr-only">{t("estimate")}: </span>
                      <bdi>{money(item.estimate.amount, item.estimate.currency)}</bdi>
                    </span>
                  )}
                  {copy.price && (
                    <span className="text-muted sm:block">
                      {t("paid", { amount: money(copy.price, copy.currency) ?? "" })}
                    </span>
                  )}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function BulkActions({ selected, onDone }: { selected: ReadonlySet<string>; onDone: () => void }) {
  const t = useTranslations("cards");
  const client = useQueryClient();
  const collections = useQuery(collectionList);
  const [target, setTarget] = useState("");
  const [confirming, setConfirming] = useState(false);
  const ids = [...selected];
  const onSuccess = async () => {
    await client.invalidateQueries({ queryKey: cardsKey });
    onDone();
  };
  const move = useMutation({
    mutationFn: (collection_id: string) =>
      unwrap(api.POST("/api/v1/cards/move", { body: { ids, collection_id } })),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/cards/remove", { body: { ids } })),
    onSuccess,
  });
  return (
    <div className="mb-3 flex flex-wrap items-center gap-3">
      <p role="status" className="text-sm font-semibold">
        {t("selected", { count: selected.size })}
      </p>
      <select
        aria-label={t("moveTo")}
        value={target}
        onChange={(event) => setTarget(event.target.value)}
        className="min-h-11 max-w-56 rounded-md border border-control bg-surface px-3 text-ink"
      >
        <option value="">{t("moveTo")}</option>
        {collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
      <Button
        variant="secondary"
        disabled={!target}
        busy={move.isPending}
        onClick={() => move.mutate(target)}
      >
        {t("move")}
      </Button>
      <Button variant="danger" onClick={() => setConfirming(true)}>
        {t("remove")}
      </Button>
      <ErrorNotice error={move.error} />
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t("removeQuestion", { count: selected.size })}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => remove.mutate()}
        busy={remove.isPending}
        error={remove.error}
      />
    </div>
  );
}
