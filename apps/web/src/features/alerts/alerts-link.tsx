"use client";

import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/cn";
import { unreadAlerts } from "./queries";

const MOST_SHOWN = 99;

/** A bell with the number of unread alerts. */
export function AlertsLink({ className }: { className?: string }) {
  const t = useTranslations("alerts");
  const path = usePathname();
  const unread = useQuery(unreadAlerts);
  const count = unread.data?.count ?? 0;
  return (
    <Link
      href="/alerts"
      aria-label={count ? t("titleUnread", { count }) : t("title")}
      aria-current={path === "/alerts" ? "page" : undefined}
      className={cn(
        "relative grid size-control place-items-center rounded-md transition-colors hover:bg-raised aria-[current]:text-action",
        "text-muted hover:text-ink",
        className,
      )}
    >
      <Bell size={18} strokeWidth={1.75} aria-hidden="true" />
      {count > 0 && (
        <span
          aria-hidden="true"
          className="absolute end-0.5 top-0.5 min-w-4 rounded-full bg-fill px-1 text-center text-2xs leading-4 font-semibold text-white"
        >
          {count > MOST_SHOWN ? `${MOST_SHOWN}+` : count}
        </span>
      )}
    </Link>
  );
}
