"use client";

import { useMutation } from "@tanstack/react-query";
import {
  Activity,
  GalleryVerticalEnd,
  Library,
  LogOut,
  PackageCheck,
  Scale,
  ScanLine,
  SlidersHorizontal,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/logo";
import { ErrorNotice } from "@/components/ui/notice";
import { AlertsLink } from "@/features/alerts/alerts-link";
import { api, unwrap } from "@/lib/api/client";
import { cn } from "@/lib/cn";

const pages = [
  { href: "/", label: "collections", icon: Library, adminOnly: false },
  { href: "/cards", label: "cards", icon: GalleryVerticalEnd, adminOnly: false },
  { href: "/opportunities", label: "advice", icon: Scale, adminOnly: false },
  { href: "/submissions", label: "submissions", icon: PackageCheck, adminOnly: false },
  { href: "/scan", label: "scan", icon: ScanLine, adminOnly: false },
  { href: "/settings", label: "settings", icon: SlidersHorizontal, adminOnly: false },
  { href: "/admin", label: "system", icon: Activity, adminOnly: true },
] as const;

/**
 * A sidebar on wide screens. On phones a bottom bar within reach of a thumb, with what is
 * rarely needed at the top instead.
 */
export function Navigation({ name, isAdmin }: { name: string; isAdmin: boolean }) {
  const t = useTranslations("nav");
  const path = usePathname();
  const signOut = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/auth/logout")),
    // A full load, so no private data stays in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/login"),
  });
  const item =
    "flex min-h-14 flex-1 flex-col items-center justify-center gap-1 rounded-md text-xs font-semibold md:min-h-11 md:flex-none md:flex-row md:justify-start md:gap-3 md:px-3 md:text-sm";

  return (
    <header className="md:sticky md:top-0 md:flex md:h-dvh md:flex-col md:border-e md:border-line md:bg-surface md:p-4">
      <div className="flex items-center justify-between px-5 pt-5 md:px-3 md:pt-2 md:pb-8">
        <Logo />
        <div className="-me-3 flex">
          <AlertsLink />
          {isAdmin && (
            <Link
              href="/admin"
              aria-label={t("system")}
              className="grid size-11 place-items-center rounded-md text-muted hover:text-ink md:hidden"
            >
              <Activity size={20} aria-hidden="true" />
            </Link>
          )}
          <button
            type="button"
            aria-label={t("signOut")}
            onClick={() => signOut.mutate()}
            className="grid size-11 place-items-center rounded-md text-muted hover:text-ink md:hidden"
          >
            <LogOut size={20} className="rtl:-scale-x-100" aria-hidden="true" />
          </button>
        </div>
      </div>
      <nav
        aria-label={t("main")}
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-surface px-2 md:static md:flex-1 md:flex-col md:gap-1 md:border-0 md:px-0"
      >
        {pages
          .filter((page) => isAdmin || !page.adminOnly)
          .map(({ href, label, icon: Icon, adminOnly }) => {
            const current = href === "/" ? path === href : path.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                aria-current={current ? "page" : undefined}
                className={cn(
                  item,
                  adminOnly && "hidden md:flex",
                  current ? "text-action md:bg-raised" : "text-muted hover:text-ink",
                )}
              >
                <Icon size={20} aria-hidden="true" />
                {t(label)}
              </Link>
            );
          })}
        <button
          type="button"
          onClick={() => signOut.mutate()}
          className={cn(item, "hidden text-muted hover:text-ink md:mt-auto md:flex")}
        >
          <LogOut size={20} className="rtl:-scale-x-100" aria-hidden="true" />
          <span>{t("signOut")}</span>
        </button>
        <p className="hidden truncate px-3 pt-2 text-sm text-muted md:block" title={name}>
          <bdi>{name}</bdi>
        </p>
      </nav>
      <ErrorNotice error={signOut.error} />
    </header>
  );
}
