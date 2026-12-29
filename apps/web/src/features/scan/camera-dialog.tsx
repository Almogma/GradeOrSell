"use client";

import { Flashlight, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { Dialog as Primitive } from "radix-ui";
import { useEffect, useRef, useState, type RefObject } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import { Camera, CameraError, grabFrame, type CameraFailure } from "./camera";
import type { InspectionClient } from "./inspection-client";
import type { Pixels, Preview } from "./protocol";
import { cardFormats, type CardFormatKey } from "./vision/card-format";
import type { CardSide } from "./vision/standards";

type CameraDialogProps = {
  side: CardSide;
  format: CardFormatKey;
  client: RefObject<InspectionClient | null>;
  onPhoto: (read: () => Promise<Pixels>) => void;
  onClose: () => void;
};

const PREVIEW_PIXELS = 120_000;
const PREVIEW_PAUSE_MS = 180;

/** Live camera with an outline of the card it sees and one instruction at a time. */
export function CameraDialog({ side, format, client, onPhoto, onClose }: CameraDialogProps) {
  const t = useTranslations("scan");
  const common = useTranslations("common");
  const video = useRef<HTMLVideoElement>(null);
  const [camera, setCamera] = useState<Camera | null>(null);
  const [failure, setFailure] = useState<CameraFailure | null>(null);
  const [frame, setFrame] = useState<{ width: number; height: number } | null>(null);
  const [preview, setPreview] = useState<Preview>(null);
  const [light, setLight] = useState(false);
  const [taking, setTaking] = useState(false);

  useEffect(() => {
    let opened: Camera | null = null;
    let closed = false;
    Camera.open().then(
      (result) => {
        if (closed) return result.close();
        opened = result;
        setCamera(result);
      },
      (error: unknown) => setFailure(error instanceof CameraError ? error.reason : "busy"),
    );
    return () => {
      closed = true;
      opened?.close();
    };
  }, []);

  useEffect(() => {
    if (camera && video.current) video.current.srcObject = camera.stream;
  }, [camera]);

  useEffect(() => {
    if (!frame) return;
    let stopped = false;
    let timer = 0;
    const look = async () => {
      const element = video.current;
      if (element?.videoWidth) {
        try {
          const full = { width: element.videoWidth, height: element.videoHeight };
          const small = grabFrame(element, PREVIEW_PIXELS);
          const pixels = { width: small.width, height: small.height, data: small.data };
          const found = await client.current?.request("preview", { frame: pixels, full, format }, [
            pixels.data.buffer,
          ]);
          if (!stopped) setPreview(found ?? null);
        } catch {
          if (!stopped) setPreview(null);
        }
      }
      if (!stopped) timer = window.setTimeout(() => void look(), PREVIEW_PAUSE_MS);
    };
    void look();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [frame, format, client]);

  const problem = preview?.findings.find((finding) => finding.level !== "good");
  const ready = preview !== null && !problem;
  const hint = !preview ? "findCard" : (problem?.advice ?? "ready");

  const shoot = () => {
    if (!camera || !video.current || taking) return;
    setTaking(true);
    const element = video.current;
    // The dialog closes when the photo exists, so the camera is still running until then.
    camera.takePhoto(element).then(
      (photo) => {
        onPhoto(() => Promise.resolve(photo));
        onClose();
      },
      () => setTaking(false),
    );
  };

  return (
    <Primitive.Root open onOpenChange={(open) => !open && onClose()}>
      <Primitive.Portal>
        <Primitive.Content
          aria-describedby={undefined}
          className="fixed inset-0 z-20 flex flex-col bg-[#0b0f17] text-white"
        >
          <div className="flex items-center justify-between gap-3 px-4 py-2">
            <Primitive.Title className="font-semibold text-lg">
              {t(side === "front" ? "photographFront" : "photographBack")}
            </Primitive.Title>
            <Primitive.Close
              aria-label={common("cancel")}
              className="grid size-control place-items-center rounded-md"
            >
              <X size={22} aria-hidden="true" />
            </Primitive.Close>
          </div>

          {failure ? (
            <div className="m-auto grid max-w-sm gap-5 p-6 text-center">
              <p role="alert">{t(`camera.${failure}`)}</p>
              <Button onClick={onClose}>{t("useFileInstead")}</Button>
            </div>
          ) : (
            <>
              <div className="relative min-h-0 flex-1" dir="ltr">
                <video
                  ref={video}
                  autoPlay
                  muted
                  playsInline
                  onLoadedMetadata={(event) =>
                    setFrame({
                      width: event.currentTarget.videoWidth,
                      height: event.currentTarget.videoHeight,
                    })
                  }
                  onResize={(event) =>
                    setFrame({
                      width: event.currentTarget.videoWidth,
                      height: event.currentTarget.videoHeight,
                    })
                  }
                  className="absolute inset-0 size-full object-contain"
                />
                {frame && <Outline frame={frame} preview={preview} ready={ready} format={format} />}
              </div>
              <p aria-live="polite" className="min-h-14 px-4 pt-4 text-center font-semibold">
                {camera ? t(`advice.${hint}`) : t("camera.starting")}
              </p>
              <div className="grid grid-cols-[1fr_auto_1fr] items-center p-4 pb-8">
                <span />
                <button
                  type="button"
                  onClick={shoot}
                  disabled={!frame}
                  aria-disabled={taking || undefined}
                  aria-label={t("takePhoto")}
                  className={cn(
                    "size-18 rounded-full border-4 border-white p-1 outline-offset-4 outline-white disabled:opacity-40",
                    taking && "animate-pulse",
                  )}
                >
                  <span
                    className={cn(
                      "block size-full rounded-full",
                      ready ? "bg-[#4ade80]" : "bg-white",
                    )}
                  />
                </button>
                {camera?.hasLight ? (
                  <button
                    type="button"
                    aria-pressed={light}
                    aria-label={t("light")}
                    onClick={() => {
                      camera.setLight(!light).then(
                        () => setLight(!light),
                        () => undefined,
                      );
                    }}
                    className="grid size-12 place-items-center justify-self-center rounded-full border border-white/40 aria-pressed:bg-white aria-pressed:text-[#0b0f17]"
                  >
                    <Flashlight size={20} aria-hidden="true" />
                  </button>
                ) : (
                  <span />
                )}
              </div>
            </>
          )}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

function Outline({
  frame,
  preview,
  ready,
  format,
}: {
  frame: { width: number; height: number };
  preview: Preview;
  ready: boolean;
  format: CardFormatKey;
}) {
  const { widthMm, heightMm, cornerRadiusMm } = cardFormats[format];
  const scale = Math.min((frame.width * 0.8) / widthMm, (frame.height * 0.8) / heightMm);
  return (
    <svg
      viewBox={`0 0 ${frame.width} ${frame.height}`}
      className="absolute inset-0 size-full"
      aria-hidden="true"
    >
      {preview ? (
        <polygon
          points={preview.quad.map((p) => `${p.x},${p.y}`).join(" ")}
          fill="none"
          stroke={ready ? "#4ade80" : "#ffffff"}
          strokeWidth={3}
          vectorEffect="non-scaling-stroke"
          strokeLinejoin="round"
        />
      ) : (
        <rect
          x={(frame.width - widthMm * scale) / 2}
          y={(frame.height - heightMm * scale) / 2}
          width={widthMm * scale}
          height={heightMm * scale}
          rx={cornerRadiusMm * scale}
          fill="none"
          stroke="#ffffff"
          strokeOpacity={0.7}
          strokeWidth={2}
          strokeDasharray="10 8"
          vectorEffect="non-scaling-stroke"
        />
      )}
    </svg>
  );
}
