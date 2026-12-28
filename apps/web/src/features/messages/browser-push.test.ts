import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api/client";
import { deviceName, forgetThisBrowser, toBase64Url } from "./browser-push";

describe("this browser", () => {
  it.each([
    [
      "Mozilla/5.0 (Linux; Android 16; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0 Mobile Safari/537.36",
      "Chrome, Android",
    ],
    [
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0 Safari/537.36 Edg/144.0",
      "Edge, Windows",
    ],
    [
      "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Mobile/15E148 Safari/604.1",
      "Safari, iPhone",
    ],
    ["something else", ""],
  ])("has a name that people recognise", (userAgent, name) => {
    expect(deviceName(userAgent)).toBe(name);
  });

  it("writes keys as the server does", () => {
    expect(toBase64Url(new Uint8Array([251, 255, 254, 0]))).toBe("-__-AA");
  });
});

describe("signing out", () => {
  const unsubscribe = vi.fn();
  // The SHA-256 of "abc", as the server keeps it.
  const own = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";

  function browserWith(getSubscription: () => Promise<unknown>) {
    const getRegistration = async () => ({ pushManager: { getSubscription } });
    vi.stubGlobal("navigator", { serviceWorker: { getRegistration } });
  }

  beforeEach(() => {
    const destinations = [
      { id: "phone", address_hash: "other" },
      { id: "here", address_hash: own },
    ];
    vi.spyOn(api, "GET").mockResolvedValue({ data: { destinations } } as never);
    vi.spyOn(api, "DELETE").mockResolvedValue({} as never);
    unsubscribe.mockReset().mockResolvedValue(true);
    browserWith(async () => ({ endpoint: "abc", unsubscribe }));
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("stops the alerts of this browser only", async () => {
    await forgetThisBrowser();
    expect(unsubscribe).toHaveBeenCalledOnce();
    expect(vi.mocked(api.DELETE).mock.calls).toEqual([
      ["/api/v1/messages/{destination_id}", { params: { path: { destination_id: "here" } } }],
    ]);
  });

  it("tells the server even when the browser fails", async () => {
    unsubscribe.mockRejectedValue(new Error("no push service"));
    await forgetThisBrowser();
    expect(api.DELETE).toHaveBeenCalledOnce();
  });

  it("goes on without an answer", async () => {
    vi.useFakeTimers();
    browserWith(() => new Promise(() => undefined));
    const done = forgetThisBrowser();
    await vi.advanceTimersByTimeAsync(3000);
    await expect(done).resolves.toBeUndefined();
  });

  it("asks nothing of a browser without alerts", async () => {
    browserWith(async () => null);
    await forgetThisBrowser();
    expect(api.GET).not.toHaveBeenCalled();
  });
});
