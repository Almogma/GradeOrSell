import type { Worker } from "tesseract.js";
import type { Pixels } from "../protocol";
import { cardFormats, type CardFormatKey } from "../vision/card-format";
import type { GrayImage } from "./gray-image";
import { readCardNumbers } from "./read-numbers";
import { PIXELS_PER_MM } from "../vision/inspector";

export interface CardNumberReader {
  /** Collector numbers printed on a flattened card, most telling first. */
  read(card: Pixels, format: CardFormatKey): Promise<string[]>;
  close(): void;
}

/** Reads print on the device. The first use downloads about 7 MB, which the browser keeps. */
export class OnDeviceNumberReader implements CardNumberReader {
  private worker: Promise<Worker> | null = null;

  async read(card: Pixels, format: CardFormatKey): Promise<string[]> {
    this.worker ??= this.start();
    const worker = await this.worker;
    const pxPerMm = card.width / cardFormats[format].widthMm;
    return readCardNumbers(
      card,
      pxPerMm,
      async (line) => (await worker.recognize(toCanvas(line))).data.text,
    );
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

function toCanvas({ width, height, gray }: GrayImage): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const image = new ImageData(width, height);
  gray.forEach((value, p) => {
    image.data.fill(value, p * 4, p * 4 + 3);
    image.data[p * 4 + 3] = 255;
  });
  canvas.getContext("2d")!.putImageData(image, 0, 0);
  return canvas;
}
