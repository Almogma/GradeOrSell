"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { states } from "@/features/cards/filters";
import { gameList, portfolio, type Part } from "@/features/cards/queries";
import { PriceUpdates } from "@/features/price-updates/price-updates";
import type { Collection } from "@/lib/api/client";
import { Composition } from "./composition";
import { PortfolioSummary } from "./summary";
import { Trends } from "./trends";

/** What happened to the value, and where it is. For everything, or for a part of it. */
export function Dashboard({ collections }: { collections: Collection[] }) {
  const t = useTranslations();
  const games = useQuery(gameList);
  const [part, setPart] = useState<Part>({});
  const found = useQuery(portfolio(part));
  const choose = (change: Part) => setPart({ ...part, ...change });
  const isPart = Object.values(part).some(Boolean);
  return (
    <div className="mt-10">
      <div className="mb-6 grid grid-cols-2 gap-3 sm:max-w-2xl sm:grid-cols-3">
        <SelectField
          label={t("cards.collection")}
          value={part.collection ?? ""}
          onChange={(event) => choose({ collection: event.target.value || undefined })}
        >
          <option value="">{t("cards.allCollections")}</option>
          {collections.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.game")}
          value={part.game ?? ""}
          onChange={(event) => choose({ game: event.target.value || undefined })}
        >
          <option value="">{t("cards.allGames")}</option>
          {games.data?.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.state")}
          value={part.state ?? ""}
          onChange={(event) =>
            choose({ state: states.find((state) => state === event.target.value) })
          }
        >
          <option value="">{t("cards.allStates")}</option>
          {states.map((state) => (
            <option key={state} value={state}>
              {t(`cards.${state}`)}
            </option>
          ))}
        </SelectField>
      </div>
      {found.isError && <ErrorNotice error={found.error} />}
      {/* The figures of everything are already at the top of the page. */}
      {isPart && found.data && <PortfolioSummary portfolio={found.data} />}
      <Trends part={part} />
      <div className="mt-8">
        <PriceUpdates />
      </div>
      {found.data && <Composition portfolio={found.data} />}
    </div>
  );
}
