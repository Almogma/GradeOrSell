import { api } from "@/lib/api/client";
import { ApiError } from "@/lib/api/error";

/** Notifications of this browser, which arrive also when the application is closed. */
const WORKER = "/push-worker.js";

export type PushState = "on" | "off" | "denied" | "needs-install" | "missing";

function isAppleTouchDevice(): boolean {
  // An iPad says that it is a Mac, but no Mac has a touch screen.
  return (
    /iPhone|iPad/.test(navigator.userAgent) ||
    (navigator.userAgent.includes("Macintosh") && navigator.maxTouchPoints > 1)
  );
}

/** It is on when the browser and the server both know about it. */
export async function pushState(serverKey: string, known: readonly string[]): Promise<PushState> {
  if (!("serviceWorker" in navigator && "PushManager" in window && "Notification" in window)) {
    return isAppleTouchDevice() ? "needs-install" : "missing";
  }
  if (Notification.permission === "denied") return "denied";
  const registration = await navigator.serviceWorker.getRegistration(WORKER);
  const subscription = await registration?.pushManager.getSubscription();
  if (!subscription || !hasKey(subscription, serverKey)) return "off";
  return known.includes(await sha256(subscription.endpoint)) ? "on" : "off";
}

export type NewSubscription = { endpoint: string; p256dh: string; auth: string; label: string };

/** Null when the user did not allow it. */
export async function subscribe(serverKey: string): Promise<NewSubscription | null> {
  if ((await Notification.requestPermission()) !== "granted") return null;
  await navigator.serviceWorker.register(WORKER);
  const { pushManager } = await navigator.serviceWorker.ready;
  const old = await pushManager.getSubscription();
  // The server got a new key. A browser keeps the old one until it is told to forget it.
  if (old && !hasKey(old, serverKey)) await old.unsubscribe();
  const made = await pushManager
    .subscribe({ userVisibleOnly: true, applicationServerKey: serverKey })
    // Some browsers come without a push service, or cannot reach it.
    .catch(() => Promise.reject(new ApiError(0, "unusable_subscription")));
  const { endpoint = "", keys = {} } = made.toJSON();
  return {
    endpoint,
    p256dh: keys.p256dh ?? "",
    auth: keys.auth ?? "",
    label: deviceName(navigator.userAgent),
  };
}

const LONGEST_WAIT = 3000;

/**
 * Before signing out: alerts of this user must not reach whoever uses the browser next.
 * Signing out goes on whatever happens here.
 */
export async function forgetThisBrowser(): Promise<void> {
  const tooLong = new Promise<void>((resolve) => setTimeout(resolve, LONGEST_WAIT));
  await Promise.race([unsubscribe().catch(() => undefined), tooLong]);
}

async function unsubscribe(): Promise<void> {
  if (!("serviceWorker" in navigator)) return;
  const registration = await navigator.serviceWorker.getRegistration(WORKER);
  const subscription = await registration?.pushManager?.getSubscription();
  if (!subscription) return;
  // Either of the two is enough to stop them, so one failure does not prevent the other.
  await Promise.allSettled([subscription.unsubscribe(), forgetAddress(subscription.endpoint)]);
}

async function forgetAddress(endpoint: string): Promise<void> {
  const [address, { data }] = await Promise.all([sha256(endpoint), api.GET("/api/v1/messages")]);
  const own = data?.destinations.find((item) => item.address_hash === address);
  if (!own) return;
  await api.DELETE("/api/v1/messages/{destination_id}", {
    params: { path: { destination_id: own.id } },
  });
}

async function sha256(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function hasKey(subscription: PushSubscription, serverKey: string): boolean {
  const key = subscription.options.applicationServerKey;
  return key !== null && toBase64Url(new Uint8Array(key)) === serverKey;
}

export function toBase64Url(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes))
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replaceAll("=", "");
}

const BROWSERS = [
  ["Edg", "Edge"],
  ["SamsungBrowser", "Samsung Internet"],
  ["Firefox", "Firefox"],
  ["Chrome", "Chrome"],
  ["Safari", "Safari"],
] as const;
const SYSTEMS = [
  ["iPhone", "iPhone"],
  ["iPad", "iPad"],
  ["Android", "Android"],
  ["Windows", "Windows"],
  ["Mac OS", "Mac"],
  ["Linux", "Linux"],
] as const;

/** Such as "Chrome, Android", so that the user recognises it in a list. */
export function deviceName(userAgent: string): string {
  const find = (names: readonly (readonly [string, string])[]) =>
    names.find(([part]) => userAgent.includes(part))?.[1];
  return [find(BROWSERS), find(SYSTEMS)].filter(Boolean).join(", ");
}
