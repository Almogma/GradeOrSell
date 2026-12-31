"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { useMoney } from "@/features/cards/describe";
import { api, unwrap } from "@/lib/api/client";
import { type NewWatch, type PriceNow, watchKey, watchlist } from "./queries";

type Prices = Record<NewWatch["grade"], Pick<PriceNow, "amount" | "sales" | "is_sure"> | null>;
type Props = {
  card: { id: string; name: string };
  /** What the card is worth today, as far as the page knows it. */
  prices: Prices;
  currency: string;
};

/** Waits for a price of a card that need not be in the collection. */
export function WatchButton(props: Props) {
  const t = useTranslations("watchlist");
  const [isOpen, setOpen] = useState(false);
  const { name } = props.card;
  return (
    <>
      <Button
        variant="secondary"
        aria-label={t("watchOf", { name })}
        className="justify-self-start"
        onClick={() => setOpen(true)}
      >
        <Eye size={14} aria-hidden="true" />
        {t("watch")}
      </Button>
      <Dialog open={isOpen} onOpenChange={setOpen} title={t("watchOf", { name })}>
        <WatchForm {...props} onDone={() => setOpen(false)} />
      </Dialog>
    </>
  );
}

function WatchForm({ card, prices, currency, onDone }: Props & { onDone: () => void }) {
  const t = useTranslations("watchlist");
  const money = useMoney();
  const client = useQueryClient();
  const [grade, setGrade] = useState<NewWatch["grade"]>("raw");
  const [direction, setDirection] = useState<NewWatch["direction"]>("below");
  const [amount, setAmount] = useState("");
  const list = useQuery(watchlist);
  const mine = list.data?.items.find(
    (item) => item.printing.id === card.id && item.grade === grade && !item.reached_at,
  );
  const save = useMutation({
    mutationFn: (body: NewWatch) => unwrap(api.POST("/api/v1/watchlist", { body })),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: watchKey });
      onDone();
    },
  });
  const now = prices[grade];
  const isThere =
    now !== null &&
    Number(amount) > 0 &&
    (direction === "below"
      ? Number(now.amount) <= Number(amount)
      : Number(now.amount) >= Number(amount));
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    save.mutate({ product_id: card.id, grade, direction, amount });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4">
      <div className="grid justify-items-start gap-1.5">
        <span className="text-sm font-medium">{t("grade")}</span>
        <Segmented
          label={t("grade")}
          value={grade}
          onChange={setGrade}
          options={[
            { value: "raw", label: t("raw") },
            { value: "10", label: t("ten") },
          ]}
        />
        <p className="text-sm text-muted">
          {now
            ? [
                t("today", { price: money(now.amount, currency) ?? "" }),
                now.sales === null ? t("byMarket") : t("bySales", { count: now.sales }),
                !now.is_sure && t("notSure"),
              ]
                .filter(Boolean)
                .join(" ")
            : grade === "10" && t("unknownTen")}
        </p>
      </div>
      <div className="grid justify-items-start gap-1.5">
        <span className="text-sm font-medium">{t("direction")}</span>
        <Segmented
          label={t("direction")}
          value={direction}
          onChange={setDirection}
          options={[
            { value: "below", label: t("below") },
            { value: "above", label: t("above") },
          ]}
        />
      </div>
      <TextField
        label={t("amount", { currency })}
        value={amount}
        onChange={(event) => setAmount(event.target.value)}
        hint={
          mine &&
          t(`waits_${mine.direction}`, {
            grade: t(grade === "10" ? "ten" : "raw"),
            amount: money(mine.amount, mine.currency) ?? "",
          })
        }
        name="amount"
        type="number"
        min={0.01}
        max={9999999}
        step="any"
        required
        dir="ltr"
      />
      {isThere && (
        <p role="status" className="text-sm">
          {t(now.is_sure ? "isThere" : "isThereUnsure")}
        </p>
      )}
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending} className="justify-self-start">
        {t("save")}
      </Button>
    </form>
  );
}
