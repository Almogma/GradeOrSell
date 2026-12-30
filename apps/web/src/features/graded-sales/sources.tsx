import { useTranslations } from "next-intl";
import { priceSources } from "@/lib/price-sources";

export const nameOfSource = (key: string) => priceSources[key]?.name ?? key;

/** Who took a median. */
export function Attribution({ keys }: { keys: Iterable<string> }) {
  const t = useTranslations("gradedPrices");
  const shown = [...new Set(keys)].map((key) => priceSources[key]).filter((source) => !!source);
  if (shown.length === 0) return null;
  return (
    <p className="mt-3 flex flex-wrap gap-x-4 text-sm text-muted">
      {shown.map(({ name, url }) => (
        <a
          key={name}
          href={url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex min-h-control items-center underline"
        >
          {t("pricesBy", { source: name })}
        </a>
      ))}
    </p>
  );
}
