import { ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import type { ReactNode } from "react";

export type Crumb = { href: string; label: ReactNode };

/** Where this page is. The page itself is the heading below, so it is not repeated here. */
export function Crumbs({ items }: { items: Crumb[] }) {
  const t = useTranslations("nav");
  return (
    <nav aria-label={t("breadcrumbs")} className="mb-1.5">
      <ol className="flex flex-wrap items-center gap-1 text-sm text-muted">
        {items.map(({ href, label }, index) => (
          <li key={href} className="flex min-w-0 items-center gap-1">
            {index > 0 && (
              <ChevronRight size={14} aria-hidden="true" className="shrink-0 rtl:-scale-x-100" />
            )}
            <Link href={href} className="truncate rounded-sm py-0.5 hover:text-ink hover:underline">
              {label}
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}

/** The top of every page: where it is, what it is called, and what can be done with all of it. */
export function PageHeader({
  title,
  intro,
  crumbs,
  actions,
}: {
  title: ReactNode;
  intro?: ReactNode;
  crumbs?: Crumb[];
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0 grow basis-64">
        {crumbs && <Crumbs items={crumbs} />}
        <h1 className="text-3xl font-semibold wrap-anywhere">{title}</h1>
        {intro && <p className="mt-1 max-w-3xl text-sm text-pretty text-muted">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
