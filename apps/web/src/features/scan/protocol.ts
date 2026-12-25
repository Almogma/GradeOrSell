import type { CardFormatKey } from "./vision/card-format";
import type { Quad } from "./vision/geometry";
import type { Inspection } from "./vision/inspector";
import type { QualityFinding } from "./vision/quality";
import type { CardSide } from "./vision/standards";

/** Pixels handed between threads without copying. */
export type Pixels = { width: number; height: number; data: Uint8ClampedArray<ArrayBuffer> };

export type Preview = { quad: Quad; findings: QualityFinding[] } | null;

export type Requests = {
  /** Look for a card in a small preview frame. `full` is the size of the real frame. */
  preview: {
    input: { frame: Pixels; full: { width: number; height: number }; format: CardFormatKey };
    output: Preview;
  };
  /** Keep a photo, so that correcting its corners does not send it again. */
  load: { input: { side: CardSide; photo: Pixels }; output: null };
  inspect: {
    input: { side: CardSide; format: CardFormatKey; corners?: Quad };
    output: (Omit<Inspection, "card"> & { card: Pixels }) | null;
  };
  /** The kept photo as a JPEG file, for saving. */
  encode: { input: { side: CardSide }; output: Blob };
  forget: { input: { side: CardSide }; output: null };
};

export type RequestKind = keyof Requests;
export type RequestMessage = {
  [K in RequestKind]: { id: number; kind: K; input: Requests[K]["input"] };
}[RequestKind];
export type ResponseMessage =
  { id: number; output: Requests[RequestKind]["output"] } | { id: number; failed: true };
