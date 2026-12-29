"use client";

import { useQuery } from "@tanstack/react-query";
import type { CSSProperties, ReactNode } from "react";
import { gameList } from "@/features/cards/queries";
import type { Game } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/** What is special about a game. Undefined while it loads and for an unknown one. */
export function useGame(slug: string): Game | undefined {
  return useQuery(gameList).data?.find((game) => game.slug === slug);
}

/** Gives everything inside the game's own colour, as `text-game` and `bg-game-soft`. */
export function GameColor({
  game,
  className,
  children,
}: {
  game: Game | undefined;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("game", className)} style={{ "--hue": game?.hue ?? 260 } as CSSProperties}>
      {children}
    </div>
  );
}

/** Two letters in the game's colour. Its name always stands beside it. */
export function GameMark({ game }: { game: Game | undefined }) {
  return (
    <span
      aria-hidden="true"
      className="game font-semibold inline-grid size-9 shrink-0 place-items-center rounded-lg bg-game-soft text-sm text-game"
      style={{ "--hue": game?.hue ?? 260 } as CSSProperties}
    >
      {game?.mark}
    </span>
  );
}
