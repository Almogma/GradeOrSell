"use client";

import { Camera as CameraIcon, ImageUp, LoaderCircle, ScanLine } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRef, useState, type ChangeEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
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
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        actions={
          <>
            <Select
              label={t("size")}
              value={scan.format}
              onChange={(event) => scan.changeFormat(event.target.value as CardFormatKey)}
            >
              {Object.keys(cardFormats).map((key) => (
                <option key={key} value={key}>
                  {t(`sizes.${key as CardFormatKey}`)}
                </option>
              ))}
            </Select>
            <ButtonLink href="/scan/grades" variant="secondary">
              {t("outcomes.title")}
            </ButtonLink>
          </>
        }
      />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        {cardSides.map((side) => {
          const state = scan.state[side];
          return (
            <Panel key={side} title={t(side)}>
              {(state.status === "empty" || state.status === "unreadable") && (
                <>
                  {state.status === "unreadable" && (
                    <p role="alert" className="mb-3 text-sm text-danger">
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
                <p
                  role="status"
                  className="flex min-h-40 items-center justify-center gap-2 text-sm text-muted"
                >
                  <LoaderCircle size={18} className="animate-spin" aria-hidden="true" />
                  {t("working")}
                </p>
              )}
              {state.status === "outline" && (
                <>
                  {!state.found && <p className="mb-3 text-sm font-medium">{t("notFound")}</p>}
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
            </Panel>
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

      <Panel title={t("limitsTitle")} className="mt-4">
        <div className="grid gap-x-8 gap-y-2 text-sm text-muted lg:grid-cols-2">
          <p>{t("limitsBody")}</p>
          <p>{t("privacy")}</p>
        </div>
      </Panel>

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
    <div className="grid justify-items-center gap-4 rounded-lg border border-dashed border-control/60 px-4 py-8 text-center">
      <span className="grid aspect-[63/88] w-16 place-items-center rounded-md border border-line bg-raised text-muted">
        <ScanLine size={24} aria-hidden="true" />
      </span>
      <p className="max-w-sm text-sm text-muted">{t(side === "front" ? "frontTip" : "backTip")}</p>
      <div className="flex flex-wrap justify-center gap-2">
        <Button onClick={onCamera}>
          <CameraIcon size={16} aria-hidden="true" />
          {t("openCamera")}
        </Button>
        <Button variant="secondary" onClick={() => input.current?.click()}>
          <ImageUp size={16} aria-hidden="true" />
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
