"use client";

import { keepPreviousData, queryOptions, useQuery } from "@tanstack/react-query";
import { ArrowRight, Search as SearchIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { Dialog as Primitive } from "radix-ui";
import { useDeferredValue, useEffect, useId, useState, type KeyboardEvent } from "react";
import { noFilters, toAddress } from "@/features/cards/filters";
import { setLabel, useCopyState, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { groups, settings, system, type Place } from "./places";

const MOST = 8;

const foundCards = (q: string) =>
  queryOptions({
    queryKey: [...cardsKey, "search", q],
    queryFn: () => unwrap(api.GET("/api/v1/cards", { params: { query: { q, limit: MOST } } })),
    enabled: q.length > 1,
    placeholderData: keepPreviousData,
  });

type Result = { id: string; href: string } & (
  { kind: "card"; card: Card } | { kind: "place"; place: Place } | { kind: "all"; text: string }
);

/** The key of K writes another letter on a keyboard that is not Latin, such as ל in Hebrew. */
const isK = ({ key, code }: globalThis.KeyboardEvent) =>
  key.toLowerCase() === "k" || (code === "KeyK" && !/^[a-z]$/i.test(key));

/** Finds a card or a page from anywhere. Opens with Ctrl K, ⌘ K or a slash. */
export function Search({ isAdmin }: { isAdmin: boolean }) {
  const t = useTranslations("search");
  const [isOpen, setOpen] = useState(false);
  useEffect(() => {
    const open = (event: globalThis.KeyboardEvent) => {
      const inField =
        event.target instanceof HTMLElement &&
        event.target.closest("input, select, textarea, [contenteditable], [role=dialog]");
      const isShortcut = (event.ctrlKey || event.metaKey) && isK(event);
      if (!isShortcut && (event.key !== "/" || inField)) return;
      event.preventDefault();
      setOpen(true);
    };
    window.addEventListener("keydown", open);
    return () => window.removeEventListener("keydown", open);
  }, []);
  return (
    <Primitive.Root open={isOpen} onOpenChange={setOpen}>
      <Primitive.Trigger className="flex size-control items-center justify-center gap-2 rounded-md text-sm text-muted transition-colors hover:text-ink sm:w-full sm:max-w-80 sm:justify-start sm:border sm:border-control/70 sm:bg-surface sm:px-2.5 sm:hover:border-control">
        <SearchIcon size={16} aria-hidden="true" className="shrink-0 max-sm:size-5" />
        <span className="flex-1 truncate text-start max-sm:sr-only">{t("placeholder")}</span>
        <kbd
          aria-hidden="true"
          className="hidden rounded-sm border border-line bg-raised px-1.5 font-sans text-2xs sm:block pointer-coarse:hidden"
        >
          Ctrl K
        </kbd>
      </Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Overlay className="fixed inset-0 z-30 bg-[#060910]/60" />
        <Primitive.Content
          aria-describedby={undefined}
          className="fixed inset-x-3 top-3 z-30 mx-auto flex max-h-[min(34rem,calc(100dvh-1.5rem))] max-w-xl animate-enter flex-col overflow-hidden overlay sm:top-[12vh]"
        >
          <Primitive.Title className="sr-only">{t("title")}</Primitive.Title>
          <Finder isAdmin={isAdmin} onDone={() => setOpen(false)} />
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

function Finder({ isAdmin, onDone }: { isAdmin: boolean; onDone: () => void }) {
  const t = useTranslations();
  const router = useRouter();
  const listId = useId();
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState(0);
  const q = useDeferredValue(text.trim());
  const found = useQuery(foundCards(q));
  const places = [...groups.flatMap((group): Place[] => [...group.places]), settings];
  if (isAdmin) places.push(system);
  const cards = q.length > 1 ? (found.data?.items ?? []) : [];
  const results: Result[] = [
    ...cards.map((card) => ({
      kind: "card" as const,
      id: card.id,
      href: `/cards/${card.id}`,
      card,
    })),
    ...((found.data?.total ?? 0) > cards.length && cards.length > 0
      ? [{ kind: "all" as const, id: "all", href: toAddress({ ...noFilters, q }), text: q }]
      : []),
    ...places
      .filter(({ label }) => t(`nav.${label}`).toLowerCase().includes(q.toLowerCase()))
      .map((place) => ({ kind: "place" as const, id: place.href, href: place.href, place })),
  ];
  const active = results[Math.min(chosen, results.length - 1)];
  const go = (href: string) => {
    onDone();
    router.push(href);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      const next = (Math.min(chosen, results.length - 1) + step + results.length) % results.length;
      setChosen(Number.isNaN(next) ? 0 : next);
      const id = results[next]?.id;
      if (id) document.getElementById(`${listId}-${id}`)?.scrollIntoView({ block: "nearest" });
    }
    if (event.key === "Enter" && active) {
      event.preventDefault();
      go(active.href);
    }
  };
  return (
    <>
      <div className="flex items-center gap-2.5 border-b border-line px-3.5">
        <SearchIcon size={18} aria-hidden="true" className="shrink-0 text-muted" />
        <input
          autoFocus
          role="combobox"
          aria-label={t("search.title")}
          aria-expanded={results.length > 0}
          aria-controls={listId}
          aria-activedescendant={active ? `${listId}-${active.id}` : undefined}
          autoComplete="off"
          spellCheck={false}
          maxLength={100}
          value={text}
          placeholder={t("search.placeholder")}
          onChange={(event) => {
            setText(event.target.value);
            setChosen(0);
          }}
          onKeyDown={onKeyDown}
          className="min-h-12 w-full min-w-0 bg-transparent text-base outline-none [unicode-bidi:plaintext] placeholder:text-muted"
        />
      </div>
      <div role="status" className="sr-only">
        {q.length > 1 && !found.isFetching && t("search.found", { count: found.data?.total ?? 0 })}
      </div>
      {results.length === 0 && !found.isFetching && (
        <p className="px-4 py-6 text-center text-sm text-muted">{t("search.nothing", { q })}</p>
      )}
      <ul
        id={listId}
        role="listbox"
        aria-label={t("search.results")}
        className="overflow-y-auto p-1.5"
      >
        {results.map((result, index) => (
          <li
            key={result.id}
            id={`${listId}-${result.id}`}
            role="option"
            aria-selected={result === active}
            onPointerMove={() => setChosen(index)}
            onClick={() => go(result.href)}
            className={cn(
              "flex min-h-10 cursor-pointer items-center gap-3 rounded-md px-2 py-1.5 text-sm",
              result === active && "bg-raised",
            )}
          >
            {result.kind === "card" && <CardResult card={result.card} />}
            {result.kind === "place" && (
              <>
                <result.place.icon
                  size={18}
                  strokeWidth={1.75}
                  aria-hidden="true"
                  className="mx-1.5 shrink-0 text-muted"
                />
                <span className="flex-1">{t(`nav.${result.place.label}`)}</span>
              </>
            )}
            {result.kind === "all" && (
              <span className="flex flex-1 items-center gap-2 px-1.5 font-medium text-action">
                {t("search.all", { count: found.data?.total ?? 0 })}
                <ArrowRight size={15} aria-hidden="true" className="rtl:-scale-x-100" />
              </span>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

function CardResult({ card }: { card: Card }) {
  const money = useMoney();
  const state = useCopyState();
  return (
    <>
      <span className="w-7 shrink-0">
        <CardPicture item={card} size="tiny" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="cut-end block truncate font-medium">
          <bdi>{card.card.name}</bdi>{" "}
          <bdi className="font-normal text-muted">{card.card.number}</bdi>
        </span>
        <span className="cut-end block truncate text-xs text-muted">
          <bdi>{setLabel(card.card)}</bdi> · <bdi>{state(card)}</bdi>
        </span>
      </span>
      <bdi className="shrink-0 font-medium">
        {money(card.estimate?.amount, card.estimate?.currency)}
      </bdi>
    </>
  );
}
