"use client";

import { ListFilter, Search, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Button } from "./button";

/**
 * Searching and filtering a list, in one row above it. A phone keeps the filters behind a
 * button, so that the list itself is in sight. `active` is how many of them limit the list.
 */
export function FilterBar({
  q = "",
  placeholder,
  onSearch,
  active,
  onClear,
  children,
}: {
  q?: string;
  placeholder?: string;
  /** Without it there is nothing to search by. */
  onSearch?: (q: string) => void;
  active: number;
  onClear: () => void;
  children?: ReactNode;
}) {
  const t = useTranslations("common");
  const id = useId();
  const [open, setOpen] = useState(false);
  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSearch?.(String(new FormData(event.currentTarget).get("q")).trim());
  };
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2">
      {onSearch && (
        <form
          // The field starts over when the search changes elsewhere, such as in a saved filter.
          key={q}
          onSubmit={search}
          role="search"
          autoComplete="off"
          className="relative min-w-0 grow basis-52 lg:max-w-56"
        >
          <Search
            size={16}
            aria-hidden="true"
            className="pointer-events-none absolute start-2.5 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            name="q"
            type="search"
            aria-label={t("search")}
            defaultValue={q}
            placeholder={placeholder}
            maxLength={100}
            enterKeyHint="search"
            className="min-h-control w-full rounded-md border border-control/70 bg-surface ps-8.5 pe-2 text-sm [unicode-bidi:plaintext] transition-colors placeholder:text-muted hover:border-control"
          />
        </form>
      )}
      {children && (
        <>
          <Button
            variant="secondary"
            aria-expanded={open}
            aria-controls={id}
            onClick={() => setOpen(!open)}
            className={cn("lg:hidden", active > 0 && "border-action text-action")}
          >
            <ListFilter size={16} aria-hidden="true" />
            {t("filters", { count: active })}
          </Button>
          <div
            id={id}
            className={cn(
              open
                ? "grid basis-full grid-cols-2 gap-2 sm:grid-cols-3 *:max-lg:w-full *:max-lg:max-w-none"
                : "hidden",
              "lg:contents lg:*:w-36",
            )}
          >
            {children}
          </div>
        </>
      )}
      {(active > 0 || q !== "") && (
        <Button variant="quiet" className="px-2" onClick={onClear}>
          <X size={15} aria-hidden="true" />
          {t("clearFilters")}
        </Button>
      )}
    </div>
  );
}
