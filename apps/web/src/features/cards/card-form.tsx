"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Library } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import {
  CheckField,
  SelectField,
  SuggestField,
  TextAreaField,
  TextField,
} from "@/components/ui/field";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { AMOUNT } from "@/lib/amounts";
import type { CardInfo, Collection, CopyInfo, Game } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";
import { rarityLabel, setCodeOf } from "@/features/games/checklist-rules";
import { useLanguageName } from "./describe";
import { conditions, currencies, grades, gradingCompanies, languages } from "./options";
import { cardsKey, setList } from "./queries";
import { readCardForm, type CardFormValues } from "./form-values";

type CardFormProps<T> = {
  card?: Partial<CardInfo>;
  copy?: Partial<CopyInfo>;
  games: Game[];
  collections: Collection[];
  defaultCurrency: string;
  /** Adding can make several copies at once. An existing card is always one. */
  withQuantity?: boolean;
  submitLabel: string;
  save: (values: CardFormValues) => Promise<T>;
  onSaved: (result: T) => void;
  children?: ReactNode;
};

export function CardForm<T>({
  card = {},
  copy = {},
  games,
  collections,
  defaultCurrency,
  withQuantity = false,
  submitLabel,
  save,
  onSaved,
  children,
}: CardFormProps<T>) {
  const t = useTranslations();
  const languageName = useLanguageName();
  const client = useQueryClient();
  const [game, setGame] = useState(card.game ?? games[0]?.slug ?? "");
  const [kind, setKind] = useState(card.kind ?? "card");
  const [company, setCompany] = useState(copy.grading_company ?? "");
  const [setCode, setSetCode] = useState(card.set_code ?? "");
  const sets = useQuery({ ...setList(game), enabled: game !== "" });
  const options = games.find((item) => item.slug === game);
  const mutation = useMutation({
    mutationFn: save,
    onSuccess: async (result) => {
      await client.invalidateQueries({ queryKey: cardsKey });
      onSaved(result);
    },
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate(readCardForm(new FormData(event.currentTarget)));
  };

  const failure = mutation.error instanceof ApiError ? mutation.error : undefined;
  const invalid = (field: string) =>
    failure?.fields.includes(field) ? t("fields.check") : undefined;
  const isCard = kind === "card";
  /** A game without editions has no field for them, unless this card has one all the same. */
  const has = (name: "editions" | "finishes" | "artworks", value: string | undefined) =>
    Boolean(options?.[name].length) || Boolean(value && value !== "Standard");
  // The usual languages of the game come first.
  const inOrder = [...languages].sort((a, b) => placeOf(options, a) - placeOf(options, b));
  const codes = sets.data?.map((set) => set.code).filter(Boolean) ?? [];
  const names = sets.data?.filter((set) => !setCode || set.code === setCode) ?? [];

  return (
    <form
      onSubmit={onSubmit}
      onChange={() => mutation.reset()}
      className="grid max-w-5xl grid-cols-[minmax(0,1fr)] gap-4"
      autoComplete="off"
    >
      <Section title={t("cards.card")}>
        <SelectField
          label={t("cards.game")}
          name="game"
          value={game}
          onChange={(event) => setGame(event.target.value)}
        >
          {games.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.kind")}
          name="kind"
          value={kind}
          onChange={(event) => setKind(event.target.value === "sealed" ? "sealed" : "card")}
        >
          <option value="card">{t("cards.kindCard")}</option>
          <option value="sealed">{t("cards.kindSealed")}</option>
        </SelectField>
        <TextField
          label={t("cards.name")}
          name="name"
          defaultValue={card.name}
          maxLength={200}
          required
          error={invalid("card.name")}
        />
        <TextField
          label={<Optional>{t("cards.number")}</Optional>}
          name="number"
          defaultValue={card.number}
          maxLength={40}
          hint={options && t("cards.numberHint", { example: options.number_example })}
          onBlur={(event) => setSetCode((code) => code || setCodeOf(options, event.target.value))}
          error={invalid("card.number")}
        />
        <SuggestField
          label={t("cards.setCode")}
          name="set_code"
          value={setCode}
          onChange={(event) => setSetCode(event.target.value)}
          suggestions={codes}
          maxLength={40}
          hint={t("cards.setHint")}
          error={invalid("card")}
        />
        <SuggestField
          label={t("cards.setName")}
          name="set_name"
          defaultValue={card.set_name}
          suggestions={names.map((set) => set.name).filter(Boolean)}
          maxLength={160}
        />
        <SelectField
          label={t("cards.language")}
          name="language"
          key={game}
          defaultValue={card.language ?? inOrder[0]}
        >
          {inOrder.map((code) => (
            <option key={code} value={code}>
              {languageName(code)}
            </option>
          ))}
        </SelectField>
        {has("artworks", card.artwork) && (
          <SuggestField
            label={<Optional>{t("cards.artwork")}</Optional>}
            name="artwork"
            defaultValue={card.artwork === "Standard" ? "" : card.artwork}
            placeholder={t("cards.standard")}
            suggestions={options?.artworks ?? []}
            maxLength={60}
          />
        )}
      </Section>

      <details
        className="panel"
        open={Boolean(card.rarity ?? card.edition ?? card.finish ?? card.detail)}
      >
        <summary className="px-4 py-3 text-lg font-semibold">{t("cards.more")}</summary>
        <div className="grid gap-4 px-4 pb-4 sm:grid-cols-2 lg:grid-cols-3">
          <SuggestField
            label={t("cards.rarity")}
            name="rarity"
            defaultValue={card.rarity}
            suggestions={
              options?.rarities.map(({ code }) => ({
                value: code,
                label: rarityLabel(options, code),
              })) ?? []
            }
            maxLength={60}
          />
          {has("finishes", card.finish) && (
            <SuggestField
              label={t("cards.finish")}
              name="finish"
              defaultValue={card.finish}
              suggestions={options?.finishes ?? []}
              maxLength={60}
            />
          )}
          {has("editions", card.edition) && (
            <SuggestField
              label={t("cards.edition")}
              name="edition"
              defaultValue={card.edition}
              suggestions={options?.editions ?? []}
              maxLength={60}
            />
          )}
          <TextField
            label={t("cards.detail")}
            name="detail"
            defaultValue={card.detail}
            maxLength={120}
            hint={t("cards.detailHint")}
          />
          <CheckField label={t("cards.promo")} name="is_promo" defaultChecked={card.is_promo} />
          <CheckField
            label={t("cards.reprint")}
            name="is_reprint"
            defaultChecked={card.is_reprint}
          />
        </div>
      </details>

      <Section title={t("cards.yourCopy")}>
        <SelectField
          label={t("cards.collection")}
          name="collection_id"
          defaultValue={copy.collection_id ?? collections[0]?.id}
        >
          {collections.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </SelectField>
        {withQuantity && (
          <TextField
            label={t("cards.quantity")}
            name="quantity"
            type="number"
            min={1}
            max={100}
            defaultValue={1}
            required
            hint={t("cards.quantityHint")}
            error={invalid("quantity")}
          />
        )}
        {isCard && (
          <SelectField
            label={t("cards.company")}
            name="grading_company"
            value={company}
            onChange={(event) => setCompany(event.target.value as typeof company)}
          >
            <option value="">{t("cards.notGraded")}</option>
            {gradingCompanies.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </SelectField>
        )}
        {isCard && !company && (
          <SelectField
            label={t("cards.condition")}
            name="condition"
            defaultValue={copy.condition ?? ""}
          >
            <option value="">{t("cards.notAssessed")}</option>
            {conditions.map((condition) => (
              <option key={condition} value={condition}>
                {t(`conditions.${condition}`)}
              </option>
            ))}
          </SelectField>
        )}
        {isCard && company && (
          <>
            <SelectField
              label={t("cards.grade")}
              name="grade"
              defaultValue={copy.grade ?? "10"}
              error={invalid("copy_info")}
            >
              {grades.map((grade) => (
                <option key={grade} value={grade}>
                  {grade}
                </option>
              ))}
              <option value="">{t("cards.noGrade")}</option>
            </SelectField>
            <TextField
              label={<Optional>{t("cards.gradeLabel")}</Optional>}
              name="grade_label"
              defaultValue={copy.grade_label}
              maxLength={40}
              hint={t("cards.gradeLabelHint")}
            />
            <TextField
              label={<Optional>{t("cards.certification")}</Optional>}
              name="certification_number"
              defaultValue={copy.certification_number}
              maxLength={40}
              dir="ltr"
            />
          </>
        )}
      </Section>

      <Section title={t("cards.purchase")}>
        <TextField
          label={<Optional>{t("cards.price")}</Optional>}
          name="price"
          defaultValue={copy.price ?? ""}
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          hint={t("cards.priceHint")}
          error={invalid("copy_info.price")}
        />
        <TextField
          label={<Optional>{t("cards.expenses")}</Optional>}
          name="expenses"
          defaultValue={copy.expenses ?? ""}
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          error={invalid("copy_info.expenses")}
        />
        <SelectField
          label={t("cards.currency")}
          name="currency"
          defaultValue={copy.currency ?? defaultCurrency}
        >
          {currencies.map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </SelectField>
        <TextField
          label={<Optional>{t("cards.acquiredOn")}</Optional>}
          name="acquired_on"
          type="date"
          defaultValue={copy.acquired_on ?? ""}
          error={invalid("copy_info.acquired_on")}
        />
        <TextField
          label={<Optional>{t("cards.source")}</Optional>}
          name="source"
          defaultValue={copy.source}
          maxLength={160}
        />
        <div className="col-span-full">
          <TextAreaField
            label={<Optional>{t("cards.notes")}</Optional>}
            name="notes"
            defaultValue={copy.notes}
            maxLength={4000}
          />
        </div>
      </Section>

      <ErrorNotice error={mutation.error} />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" busy={mutation.isPending}>
          {submitLabel}
        </Button>
        {children}
        <p role="status" className="text-sm font-medium text-good">
          {mutation.isSuccess ? t("cards.saved") : ""}
        </p>
      </div>
    </form>
  );
}

function placeOf(game: Game | undefined, language: string): number {
  const place = game?.languages.indexOf(language) ?? -1;
  return place < 0 ? languages.length : place;
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Panel title={title}>
      <fieldset className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <legend className="sr-only">{title}</legend>
        {children}
      </fieldset>
    </Panel>
  );
}

function Optional({ children }: { children: ReactNode }) {
  const t = useTranslations("cards");
  return (
    <>
      {children} <span className="font-normal text-muted">({t("optional")})</span>
    </>
  );
}

export function NeedCollection() {
  const t = useTranslations();
  return (
    <Empty icon={Library} title={t("cards.needCollection")}>
      <ButtonLink href="/">{t("collections.create")}</ButtonLink>
    </Empty>
  );
}
