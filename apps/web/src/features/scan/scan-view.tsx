"use client";

import { Camera as CameraIcon, ImageUp, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRef, useState, type ChangeEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { decodePhoto } from "./camera";
import { CameraDialog } from "./camera-dialog";
import { OutlineEditor } from "./outline-editor";
import { SavePanel } from "./save-panel";
import { SideReport } from "./side-report";
import { useScan } from "./use-scan";
import { cardFormats, type CardFormatKey } from "./vision/card-format";
import type { CardSide } from "./vision/standards";

const cardSides = ["front", "back"] as const;

export function ScanView({ initialCard }: { initialCard: string | null }) {
  const t = useTranslations("scan");
  const scan = useScan();
  const [cardId, setCardId] = useState(initialCard);
  const [shooting, setShooting] = useState<CardSide | null>(null);

  const measured = cardSides.flatMap((side) => {
    const state = scan.state[side];
    if (state.status !== "done") return [];
    const { reading, moved } = state;
    return [{ side, reading, moved, readPhoto: () => scan.readPhoto(side) }];
  });
  const unfinished = cardSides.some((side) =>
    ["working", "outline"].includes(scan.state[side].status),
  );

  return (
    <>
      <h1 className="label-type text-3xl">{t("title")}</h1>
      <p className="mt-2 max-w-prose text-muted">{t("intro")}</p>
      <Link
        href="/scan/grades"
        className="mt-2 inline-block text-sm font-semibold text-action hover:underline"
      >
        {t("outcomes.title")}
      </Link>
      <div className="my-6 max-w-xs">
        <SelectField
          label={t("size")}
          value={scan.format}
          onChange={(event) => scan.changeFormat(event.target.value as CardFormatKey)}
        >
          {Object.keys(cardFormats).map((key) => (
            <option key={key} value={key}>
              {t(`sizes.${key as CardFormatKey}`)}
            </option>
          ))}
        </SelectField>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-2">
        {cardSides.map((side) => {
          const state = scan.state[side];
          return (
            <section
              key={side}
              aria-labelledby={`${side}-title`}
              className="rounded-xl border border-line bg-surface p-5"
            >
              <h2 id={`${side}-title`} className="label-type mb-4 text-xl">
                {t(side)}
              </h2>
              {(state.status === "empty" || state.status === "unreadable") && (
                <>
                  {state.status === "unreadable" && (
                    <p role="alert" className="mb-4 text-danger">
                      {t("unreadable")}
                    </p>
                  )}
                  <PhotoSource
                    side={side}
                    onCamera={() => setShooting(side)}
                    onFile={(file) => void scan.add(side, () => decodePhoto(file))}
                  />
                </>
              )}
              {state.status === "working" && (
                <p role="status" className="flex min-h-40 items-center justify-center gap-3">
                  <LoaderCircle size={20} className="animate-spin" aria-hidden="true" />
                  {t("working")}
                </p>
              )}
              {state.status === "outline" && (
                <>
                  {!state.found && <p className="mb-4 font-semibold">{t("notFound")}</p>}
                  <OutlineEditor
                    photo={state.photo}
                    quad={state.quad}
                    onConfirm={(quad) => void scan.setOutline(side, state.photo, quad)}
                  />
                  <Button variant="quiet" className="mt-3" onClick={() => scan.clear(side)}>
                    {t("retake")}
                  </Button>
                </>
              )}
              {state.status === "done" && (
                <SideReport
                  side={side}
                  reading={state.reading}
                  moved={state.moved}
                  onMoveBorder={(border, width) => scan.moveBorder(side, border, width)}
                  onEditOutline={() => scan.editOutline(side, state.photo, state.reading.quad)}
                  onRetake={() => scan.clear(side)}
                />
              )}
            </section>
          );
        })}
      </div>

      {measured.length > 0 && !unfinished && (
        <SavePanel
          // Another photo is another scan, which can be saved again.
          key={measured.map(({ side, reading }) => `${side}${reading.photoId}`).join()}
          sides={measured}
          cardId={cardId}
          onChooseCard={setCardId}
        />
      )}

      <section className="mt-8 max-w-prose">
        <h2 className="label-type text-lg">{t("limitsTitle")}</h2>
        <p className="mt-2 text-muted">{t("limitsBody")}</p>
        <p className="mt-2 text-muted">{t("privacy")}</p>
      </section>

      {shooting && (
        <CameraDialog
          side={shooting}
          format={scan.format}
          client={scan.client}
          onPhoto={(read) => void scan.add(shooting, read)}
          onClose={() => setShooting(null)}
        />
      )}
    </>
  );
}

function PhotoSource({
  side,
  onCamera,
  onFile,
}: {
  side: CardSide;
  onCamera: () => void;
  onFile: (file: File) => void;
}) {
  const t = useTranslations("scan");
  const input = useRef<HTMLInputElement>(null);
  const choose = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) onFile(file);
  };
  return (
    <div className="grid gap-4">
      <p className="text-sm text-muted">{t(side === "front" ? "frontTip" : "backTip")}</p>
      <div className="flex flex-wrap gap-3">
        <Button onClick={onCamera}>
          <CameraIcon size={18} aria-hidden="true" />
          {t("openCamera")}
        </Button>
        <Button variant="secondary" onClick={() => input.current?.click()}>
          <ImageUp size={18} aria-hidden="true" />
          {t("choosePhoto")}
        </Button>
      </div>
      <input
        ref={input}
        type="file"
        accept="image/*"
        onChange={choose}
        aria-label={t(side === "front" ? "photoOfFront" : "photoOfBack")}
        className="sr-only"
        tabIndex={-1}
      />
    </div>
  );
}
