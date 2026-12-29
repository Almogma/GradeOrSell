"use client";

import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/logo";
import { cn } from "@/lib/cn";
import { groups, isCurrent, settings, system, type Place } from "./places";

/** Shown only where the sidebar is wide: its own choice counts from a large screen on. */
const whenWide = "hidden lg:group-data-[sidebar=open]/shell:block";

/** The pages by what they are for. Narrow it is a rail of icons, which name themselves. */
export function Sidebar({ isAdmin, onToggle }: { isAdmin: boolean; onToggle: () => void }) {
  const t = useTranslations("nav");
  return (
    <nav
      aria-label={t("main")}
      className="sticky top-0 z-10 hidden h-dvh flex-col overflow-y-auto border-e border-line bg-surface px-2.5 py-3 md:flex"
    >
      <Link href="/" className="mb-4 flex min-h-9 items-center rounded-md px-1.5">
        <Logo iconOnly />
        <span
          aria-hidden="true"
          className={cn("ms-2.5 text-lg font-semibold tracking-tight", whenWide)}
        >
          GradeOrSell
        </span>
      </Link>
      <div className="flex flex-1 flex-col gap-4">
        {groups.map(({ label, places }) => (
          <div key={label}>
            <p className={cn("px-2 pb-1 text-2xs font-medium text-muted", whenWide)}>{t(label)}</p>
            <ul className="grid gap-0.5">
              {places.map((place) => (
                <Item key={place.href} place={place} />
              ))}
            </ul>
          </div>
        ))}
        <ul className="mt-auto grid gap-0.5 border-t border-line pt-3">
          <Item place={settings} />
          {isAdmin && <Item place={system} />}
          <li className="hidden lg:block">
            <button
              type="button"
              onClick={onToggle}
              title={t("toggleSidebar")}
              className="flex min-h-8 w-full items-center gap-2.5 rounded-md px-2 text-sm text-muted transition-colors hover:bg-raised hover:text-ink pointer-coarse:min-h-control"
            >
              <PanelLeftClose
                size={18}
                aria-hidden="true"
                className="hidden shrink-0 group-data-[sidebar=open]/shell:block rtl:-scale-x-100"
              />
              <PanelLeftOpen
                size={18}
                aria-hidden="true"
                className="shrink-0 group-data-[sidebar=open]/shell:hidden rtl:-scale-x-100"
              />
              <span aria-hidden="true" className={whenWide}>
                {t("collapse")}
              </span>
              <span className="sr-only">{t("toggleSidebar")}</span>
            </button>
          </li>
        </ul>
      </div>
    </nav>
  );
}

function Item({ place }: { place: Place }) {
  const t = useTranslations("nav");
  const isHere = isCurrent(place, usePathname());
  const { href, label, icon: Icon } = place;
  return (
    <li>
      <Link
        href={href}
        title={t(label)}
        aria-current={isHere ? "page" : undefined}
        className={cn(
          "flex min-h-8 items-center gap-2.5 rounded-md px-2 text-sm font-medium transition-colors pointer-coarse:min-h-control",
          isHere ? "bg-action-soft text-action" : "text-muted hover:bg-raised hover:text-ink",
        )}
      >
        <Icon size={18} strokeWidth={1.75} aria-hidden="true" className="shrink-0" />
        <span className="truncate max-lg:sr-only lg:group-data-[sidebar=narrow]/shell:sr-only">
          {t(label)}
        </span>
      </Link>
    </li>
  );
}
