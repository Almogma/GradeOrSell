"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useMoney } from "@/features/cards/describe";
import { Panel } from "@/components/ui/panel";
import type { Portfolio } from "@/lib/api/client";
import { gameAddress } from "./addresses";
import { GameMark, useGame } from "./game";

/** One tile for each game that has cards here, and its own page behind it. */
export function GameTiles({ portfolio }: { portfolio: Portfolio }) {
  const t = useTranslations("games");
  const games = portfolio.by_game.filter(({ key }) => key !== null);
  if (games.length === 0) return null;
  return (
    <Panel title={t("yours")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {games.map((part) => (
          <Tile key={part.key} part={part} currency={portfolio.currency} />
        ))}
      </ul>
    </Panel>
  );
}

function Tile({ part, currency }: { part: Portfolio["by_game"][number]; currency: string }) {
  const t = useTranslations("games");
  const money = useMoney();
  const game = useGame(part.key ?? "");
  return (
    <li>
      <Link
        href={gameAddress(part.key ?? "")}
        className="flex items-center gap-3 px-4 py-2 hover:bg-raised"
      >
        <GameMark game={game} />
        <span className="min-w-0 flex-1">
          <bdi className="block text-sm font-medium wrap-anywhere">{part.name}</bdi>
          <span className="block text-xs text-muted">{t("copies", { count: part.copies })}</span>
        </span>
        {part.priced > 0 && (
          <bdi className="text-sm font-semibold">{money(part.amount, currency)}</bdi>
        )}
      </Link>
    </li>
  );
}
