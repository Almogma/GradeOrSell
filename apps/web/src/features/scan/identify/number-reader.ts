import type { Worker } from "tesseract.js";
import type { Pixels } from "../protocol";
import { cardFormats, type CardFormatKey } from "../vision/card-format";
import { findCardNumbers } from "./card-numbers";
import { findTextLines, type TextLine } from "./text-lines";
import { PIXELS_PER_MM } from "../vision/inspector";

export interface CardNumberReader {
  /** Collector numbers printed on a flattened card, most telling first. */
  read(card: Pixels, format: CardFormatKey): Promise<string[]>;
  close(): void;
}

/** The foot of the card, where all supported games print the number. */
const STRIP_MM = 11;
const READING_SIZES = [1, 1.5, 2];

/** Reads print on the device. The first use downloads about 7 MB, which the browser keeps. */
export class OnDeviceNumberReader implements CardNumberReader {
  private worker: Promise<Worker> | null = null;

  async read(card: Pixels, format: CardFormatKey): Promise<string[]> {
    this.worker ??= this.start();
    const worker = await this.worker;
    const lines = findTextLines(card, card.width / cardFormats[format].widthMm, STRIP_MM);
    const texts: string[] = [];
    for (const line of lines) {
      // Reading at several sizes catches most single mistakes, above all in "-" and "/".
      for (const scale of READING_SIZES) {
        texts.push((await worker.recognize(toCanvas(line, scale))).data.text);
      }
    }
    return findCardNumbers(texts.join("\n"));
  }

  close() {
    void this.worker?.then((worker) => worker.terminate()).catch(() => undefined);
    this.worker = null;
  }

  private async start(): Promise<Worker> {
    const { createWorker, OEM, PSM } = await import("tesseract.js");
    const base = new URL("/ocr", window.location.origin).href;
    const worker = await createWorker("eng", OEM.LSTM_ONLY, {
      workerPath: `${base}/worker.min.js`,
      corePath: base,
      langPath: base,
      // Started from its own address, so the page needs no exception for blob scripts.
      workerBlobURL: false,
    });
    await worker.setParameters({
      tessedit_pageseg_mode: PSM.SINGLE_LINE,
      // The flattened card has a known scale, so the reader need not guess it.
      user_defined_dpi: String(Math.round(PIXELS_PER_MM * 25.4)),
      tessedit_char_whitelist: "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/",
    });
    return worker;
  }
}

function toCanvas({ width, height, gray }: TextLine, scale: number): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const image = new ImageData(width, height);
  gray.forEach((value, p) => {
    image.data.fill(value, p * 4, p * 4 + 3);
    image.data[p * 4 + 3] = 255;
  });
  canvas.getContext("2d")!.putImageData(image, 0, 0);
  if (scale === 1) return canvas;
  const larger = document.createElement("canvas");
  larger.width = Math.round(width * scale);
  larger.height = Math.round(height * scale);
  larger.getContext("2d")!.drawImage(canvas, 0, 0, larger.width, larger.height);
  return larger;
}
