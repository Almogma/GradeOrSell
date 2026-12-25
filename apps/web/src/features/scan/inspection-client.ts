import type { RequestKind, RequestMessage, Requests, ResponseMessage } from "./protocol";

type Waiting = { resolve: (output: never) => void; reject: (error: Error) => void };

/** Sends work to the inspection worker and matches answers to questions. */
export class InspectionClient {
  private readonly worker = new Worker(new URL("./inspection.worker.ts", import.meta.url), {
    type: "module",
  });
  private readonly waiting = new Map<number, Waiting>();
  private nextId = 1;

  constructor() {
    this.worker.onmessage = ({ data }: MessageEvent<ResponseMessage>) => {
      const request = this.waiting.get(data.id);
      this.waiting.delete(data.id);
      if ("failed" in data) request?.reject(new Error("Inspection failed"));
      else request?.resolve(data.output as never);
    };
    this.worker.onerror = () => this.failAll("Inspection worker stopped");
  }

  request<K extends RequestKind>(
    kind: K,
    input: Requests[K]["input"],
    transfer: Transferable[] = [],
  ): Promise<Requests[K]["output"]> {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.waiting.set(id, { resolve, reject });
      this.worker.postMessage({ id, kind, input } as RequestMessage, transfer);
    });
  }

  close() {
    this.worker.terminate();
    this.failAll("Inspection closed");
  }

  private failAll(reason: string) {
    for (const { reject } of this.waiting.values()) reject(new Error(reason));
    this.waiting.clear();
  }
}
