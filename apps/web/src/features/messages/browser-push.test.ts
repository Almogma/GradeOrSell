import { describe, expect, it } from "vitest";
import { deviceName, toBase64Url } from "./browser-push";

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
