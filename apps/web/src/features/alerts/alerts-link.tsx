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
        "relative grid size-11 place-items-center rounded-md aria-[current]:text-action",
        "text-muted hover:text-ink",
        className,
      )}
    >
      <Bell size={20} aria-hidden="true" />
      {count > 0 && (
        <span
          aria-hidden="true"
          className="absolute end-0.5 top-0.5 min-w-5 rounded-full bg-action px-1 text-center text-xs leading-5 font-semibold text-on-action"
        >
          {count > MOST_SHOWN ? `${MOST_SHOWN}+` : count}
        </span>
      )}
    </Link>
  );
}
