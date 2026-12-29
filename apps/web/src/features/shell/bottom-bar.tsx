"use client";

import { Menu as MenuIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Dialog } from "@/components/ui/dialog";
import { cn } from "@/lib/cn";
import { groups, isCurrent, settings, system, thumbPlaces, type Place } from "./places";

const item =
  "flex min-h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 text-2xs font-medium";

/** On a phone: what is used most within reach of a thumb, and the rest one press away. */
export function BottomBar({ isAdmin }: { isAdmin: boolean }) {
  const t = useTranslations("nav");
  const path = usePathname();
  const [isOpen, setOpen] = useState(false);
  const inBar = thumbPlaces.some((place) => isCurrent(place, path));
  const bottom: Place[] = isAdmin ? [settings, system] : [settings];
  return (
    <nav
      aria-label={t("main")}
      className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-surface px-1 pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      {thumbPlaces.map((place) => {
        const isHere = isCurrent(place, path);
        return (
          <Link
            key={place.href}
            href={place.href}
            aria-current={isHere ? "page" : undefined}
            className={cn(item, isHere ? "text-action" : "text-muted")}
          >
            <place.icon size={20} strokeWidth={1.75} aria-hidden="true" />
            <span className="max-w-full truncate px-0.5">
              {t(place.label === "worthGrading" ? "worthGradingShort" : place.label)}
            </span>
          </Link>
        );
      })}
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        className={cn(item, inBar ? "text-muted" : "text-action")}
      >
        <MenuIcon size={20} strokeWidth={1.75} aria-hidden="true" />
        {t("more")}
      </button>
      <Dialog open={isOpen} onOpenChange={setOpen} title={t("allPages")}>
        <div className="grid gap-4">
          {[...groups, { label: "groupAccount" as const, places: bottom }].map(
            ({ label, places }) => (
              <section key={label} aria-label={t(label)}>
                <p aria-hidden="true" className="pb-1 caption">
                  {t(label)}
                </p>
                <ul className="grid grid-cols-2 gap-1.5">
                  {places.map((place) => (
                    <li key={place.href}>
                      <Link
                        href={place.href}
                        onClick={() => setOpen(false)}
                        aria-current={isCurrent(place, path) ? "page" : undefined}
                        className="flex min-h-11 items-center gap-2 rounded-md border border-line px-2.5 text-sm font-medium aria-[current]:border-action aria-[current]:text-action"
                      >
                        <place.icon
                          size={18}
                          strokeWidth={1.75}
                          aria-hidden="true"
                          className="shrink-0"
                        />
                        <span className="min-w-0 wrap-anywhere">{t(place.label)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            ),
          )}
        </div>
      </Dialog>
    </nav>
  );
}
