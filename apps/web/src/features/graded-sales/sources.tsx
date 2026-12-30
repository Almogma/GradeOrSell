import { useTranslations } from "next-intl";

/** Who took a median. They ask for a link where their prices show. */
const sources: Record<string, { name: string; url: string }> = {
  oneprice: { name: "OnePrice", url: "https://oneprice.io" },
};

export const nameOfSource = (key: string) => sources[key]?.name ?? key;

export function Attribution({ keys }: { keys: Iterable<string> }) {
  const t = useTranslations("gradedPrices");
  const shown = [...new Set(keys)].map((key) => sources[key]).filter((source) => !!source);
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
