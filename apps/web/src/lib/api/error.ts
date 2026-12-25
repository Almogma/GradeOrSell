import type messages from "@/messages/en.json";
import type { components } from "./schema";

export type ErrorKey = keyof (typeof messages)["errors"];

const KNOWN: ReadonlySet<string> = new Set<ErrorKey>([
  "invalid_input",
  "invalid_credentials",
  "wrong_password",
  "second_factor_required",
  "second_factor_rejected",
  "wrong_code",
  "two_factor_on",
  "two_factor_off",
  "last_administrator",
  "email_taken",
  "registration_closed",
  "rate_limited",
  "collection_name_taken",
  "collection_not_empty",
  "certification_taken",
  "card_name_conflict",
  "unknown_game",
  "unreadable_file",
  "file_too_large",
  "import_finished",
  "import_changed",
  "unusable_photo",
  "too_many_photos",
  "not_assessable",
  "not_found",
  "forbidden",
  "service_unavailable",
]);

/** A failed request, reduced to what the interface can explain. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly key: ErrorKey,
    readonly fields: readonly string[] = [],
    /** Values that explain the problem, such as the name that is already taken. */
    readonly context: Readonly<Record<string, string>> = {},
  ) {
    super(key);
    this.name = "ApiError";
  }
}

export function toApiError(status: number, body: unknown): ApiError {
  const error = (body as Partial<components["schemas"]["ErrorResponse"]> | undefined)?.error;
  const key = error && KNOWN.has(error.code) ? (error.code as ErrorKey) : "unknown";
  return new ApiError(status, key, error?.fields?.map((item) => item.field) ?? [], error?.context);
}

/** Anything that is not an API answer means the request never got one. */
export function errorKey(error: unknown): ErrorKey {
  return error instanceof ApiError ? error.key : "network";
}
