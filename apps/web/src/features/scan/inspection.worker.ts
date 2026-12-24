import type { Pixels, RequestMessage, Requests, ResponseMessage } from "./protocol";
import { cardFormats } from "./vision/card-format";
import { scaleQuad } from "./vision/geometry";
import { CardInspector } from "./vision/inspector";
import { SurfaceCardLocator } from "./vision/locate";
import { outlineChecks } from "./vision/quality";
import { Raster } from "./vision/raster";
import type { CardSide } from "./vision/standards";

/** Runs the measurements away from the page, which stays responsive on a phone. */
class InspectionWorker {
  private readonly inspector = new CardInspector();
  private readonly previewLocator = new SurfaceCardLocator(320, false);
  private readonly checks = outlineChecks();
  private readonly photos = new Map<CardSide, Raster>();

  handle(message: RequestMessage): Requests[RequestMessage["kind"]]["output"] {
    switch (message.kind) {
      case "preview":
        return this.preview(message.input);
      case "load":
        this.photos.set(message.input.side, toRaster(message.input.photo));
        return null;
      case "inspect": {
        const photo = this.photos.get(message.input.side);
        if (!photo) throw new Error("No photo loaded");
        return this.inspector.inspect(photo, message.input.format, message.input.corners);
      }
      case "forget":
        this.photos.delete(message.input.side);
        return null;
    }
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

const worker = new InspectionWorker();
const scope = self as unknown as {
  onmessage: (event: MessageEvent<RequestMessage>) => void;
  postMessage: (message: ResponseMessage, transfer: Transferable[]) => void;
};

scope.onmessage = ({ data: message }) => {
  try {
    const output = worker.handle(message);
    const transfer = output && "card" in output ? [output.card.data.buffer] : [];
    scope.postMessage({ id: message.id, output }, transfer);
  } catch (error) {
    console.warn("Inspection failed", error);
    scope.postMessage({ id: message.id, failed: true }, []);
  }
};
