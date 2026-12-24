import type { Pixels } from "./protocol";

/** Older iPhones refuse to draw canvases larger than 16.7 megapixels. */
const MAX_PIXELS = 12_000_000;

export type CameraFailure = "insecure" | "denied" | "missing" | "busy";

export class CameraError extends Error {
  constructor(readonly reason: CameraFailure) {
    super(`Camera unavailable: ${reason}`);
  }
}

type ExtendedCapabilities = MediaTrackCapabilities & { torch?: boolean };
type PhotoTaker = { takePhoto: () => Promise<Blob> };

/** The rear camera of the device. */
export class Camera {
  private constructor(
    readonly stream: MediaStream,
    private readonly track: MediaStreamTrack,
  ) {}

  static async open(): Promise<Camera> {
    // Browsers only offer the camera to pages loaded over HTTPS or from localhost.
    if (!navigator.mediaDevices?.getUserMedia) throw new CameraError("insecure");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 3840 },
          height: { ideal: 2160 },
        },
      });
      return new Camera(stream, stream.getVideoTracks()[0]!);
    } catch (error) {
      const name = error instanceof DOMException ? error.name : "";
      if (name === "NotAllowedError" || name === "SecurityError") throw new CameraError("denied");
      if (name === "NotFoundError" || name === "OverconstrainedError")
        throw new CameraError("missing");
      throw new CameraError("busy");
    }
  }

  get hasLight(): boolean {
    const capabilities = this.track.getCapabilities?.() as ExtendedCapabilities | undefined;
    return capabilities?.torch === true;
  }

  async setLight(on: boolean) {
    await this.track.applyConstraints({ advanced: [{ torch: on } as MediaTrackConstraintSet] });
  }

  /** A full-resolution still where the browser can take one, else the current frame. */
  async takePhoto(video: HTMLVideoElement): Promise<Pixels> {
    const Taker = (
      window as unknown as { ImageCapture?: new (track: MediaStreamTrack) => PhotoTaker }
    ).ImageCapture;
    if (Taker) {
      try {
        return await decodePhoto(await new Taker(this.track).takePhoto());
      } catch {
        // Some devices list the feature and then fail. The frame below is good enough.
      }
    }
    return grabFrame(video);
  }

  close() {
    for (const track of this.stream.getTracks()) track.stop();
  }
}

/** Decodes a photo the right way up. Rejects for a file that is not a readable image. */
export async function decodePhoto(file: Blob): Promise<Pixels> {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  try {
    return draw(bitmap, bitmap.width, bitmap.height, MAX_PIXELS);
  } finally {
    bitmap.close();
  }
}

export function grabFrame(video: HTMLVideoElement, maxPixels = MAX_PIXELS): Pixels {
  return draw(video, video.videoWidth, video.videoHeight, maxPixels);
}

function draw(source: CanvasImageSource, width: number, height: number, maxPixels: number): Pixels {
  const scale = Math.min(1, Math.sqrt(maxPixels / (width * height)));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context || !canvas.width || !canvas.height) throw new Error("No picture to read");
  context.imageSmoothingQuality = "high";
  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  return context.getImageData(0, 0, canvas.width, canvas.height);
}
