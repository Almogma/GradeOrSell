import type { Pixels, RequestMessage, Requests, ResponseMessage } from "./protocol";
import { cardFormats } from "./vision/card-format";
import { scaleQuad } from "./vision/geometry";
import { CardInspector } from "./vision/inspector";
import { CardOutlineLocator } from "./vision/locate";
import { outlineChecks } from "./vision/quality";
import { Raster } from "./vision/raster";
import type { CardSide } from "./vision/standards";

/** Runs the measurements away from the page, which stays responsive on a phone. */
class InspectionWorker {
  private readonly inspector = new CardInspector();
  private readonly previewLocator = new CardOutlineLocator(320, false);
  private readonly checks = outlineChecks();
  private readonly photos = new Map<CardSide, Raster>();

  async handle(message: RequestMessage): Promise<Requests[RequestMessage["kind"]]["output"]> {
    switch (message.kind) {
      case "preview":
        return this.preview(message.input);
      case "load":
        this.photos.set(message.input.side, toRaster(message.input.photo));
        return null;
      case "inspect": {
        const { side, format, corners } = message.input;
        return this.inspector.inspect(this.photo(side), format, corners);
      }
      case "encode":
        return encode(this.photo(message.input.side));
      case "forget":
        this.photos.delete(message.input.side);
        return null;
    }
  }

  private photo(side: CardSide): Raster {
    const photo = this.photos.get(side);
    if (!photo) throw new Error("No photo loaded");
    return photo;
  }

  private preview({ frame, full, format: key }: Requests["preview"]["input"]) {
    const format = cardFormats[key];
    const found = this.previewLocator.locate(toRaster(frame), format);
    if (!found) return null;
    const quad = scaleQuad(found.quad, full.width / frame.width);
    return { quad, findings: this.checks.map((check) => check.run({ photo: full, quad, format })) };
  }
}

const toRaster = ({ width, height, data }: Pixels) => new Raster(width, height, data);

/** The API accepts up to 8 MB. A photo with much fine detail is compressed further. */
const MAX_BYTES = 8 * 1024 * 1024;

async function encode({ width, height, data }: Raster): Promise<Blob> {
  const canvas = new OffscreenCanvas(width, height);
  canvas.getContext("2d")!.putImageData(new ImageData(data, width, height), 0, 0);
  for (const quality of [0.92, 0.85, 0.7]) {
    const file = await canvas.convertToBlob({ type: "image/jpeg", quality });
    if (file.size <= MAX_BYTES) return file;
  }
  throw new Error("Photo too large");
}

const worker = new InspectionWorker();
const scope = self as unknown as {
  onmessage: (event: MessageEvent<RequestMessage>) => void;
  postMessage: (message: ResponseMessage, transfer: Transferable[]) => void;
};

scope.onmessage = async ({ data: message }) => {
  try {
    const output = await worker.handle(message);
    const transfer = output && "card" in output ? [output.card.data.buffer] : [];
    scope.postMessage({ id: message.id, output }, transfer);
  } catch (error) {
    console.warn("Inspection failed", error);
    scope.postMessage({ id: message.id, failed: true }, []);
  }
};
