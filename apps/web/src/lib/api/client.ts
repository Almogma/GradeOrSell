import createClient from "openapi-fetch";
import { toApiError } from "./error";
import type { components, paths } from "./schema";

export type CurrentUser = components["schemas"]["CurrentUser"];
export type Collection = components["schemas"]["CollectionOut"];
export type Preferences = components["schemas"]["Preferences"];
export type SystemStatus = components["schemas"]["SystemStatus"];

export const api = createClient<paths>();

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Return the data, or throw an ApiError. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (response.ok) return data as T;
  throw toApiError(response.status, error);
}
