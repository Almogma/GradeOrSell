import "server-only";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import type { CurrentUser } from "./client";
import type { components } from "./schema";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

async function get(path: string): Promise<Response> {
  const requestId = (await headers()).get("x-request-id");
  return fetch(`${API}/api/v1${path}`, {
    headers: {
      cookie: (await cookies()).toString(),
      ...(requestId ? { "x-request-id": requestId } : {}),
    },
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
}

/** The signed-in user, or null. Throws when the API cannot answer. */
export const findUser = cache(async (): Promise<CurrentUser | null> => {
  const response = await get("/me");
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return response.json();
});

export async function requireUser(): Promise<CurrentUser> {
  return (await findUser()) ?? redirect("/login");
}

export async function registrationOpen(): Promise<boolean> {
  const response = await get("/auth/options");
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  const options: components["schemas"]["AuthOptions"] = await response.json();
  return options.registration_open;
}
