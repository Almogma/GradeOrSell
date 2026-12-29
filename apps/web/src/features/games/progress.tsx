"use client";

import { useTranslations } from "next-intl";

/** How much of a set is here, in the game's colour. The words beside it say the same. */
export function Progress({ have, cards }: { have: number; cards: number | null }) {
  const t = useTranslations("games");
  if (cards === null) return <span className="text-xs text-muted">{t("different", { have })}</span>;
  return (
    <span className="block">
      <span className="flex justify-between gap-3 text-xs">
        <span>
          <bdi className="font-medium">{t("of", { have, cards })}</bdi>
        </span>
        <span className="text-muted">{t("percent", { value: have / cards })}</span>
      </span>
      <span
        aria-hidden="true"
        className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-game-soft"
      >
        <span className="block h-full bg-game" style={{ width: `${(have / cards) * 100}%` }} />
      </span>
    </span>
  );
}
