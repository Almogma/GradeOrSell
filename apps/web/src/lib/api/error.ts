import type messages from "@/messages/en.json";
import type { components } from "./schema";

export type ErrorKey = keyof (typeof messages)["errors"];

/** Naming every message here is checked by the compiler, so none can be forgotten. */
const KNOWN = {
  already_sold: true,
  already_submitted: true,
  assistant_off: true,
  card_changed: true,
  card_name_conflict: true,
  certificate_unknown: true,
  certification_taken: true,
  channel_off: true,
  collection_name_taken: true,
  collection_not_empty: true,
  cost_known: true,
  currency_missing: true,
  default_plan: true,
  email_taken: true,
  feature_off: true,
  file_too_large: true,
  filter_name_taken: true,
  forbidden: true,
  import_changed: true,
  import_finished: true,
  in_submission: true,
  invalid_credentials: true,
  invalid_input: true,
  last_administrator: true,
  link_expired: true,
  network: true,
  no_condition: true,
  no_price_source: true,
  no_grade_column: true,
  no_sold_price: true,
  no_value_to_split: true,
  not_assessable: true,
  not_delivered: true,
  not_found: true,
  not_gradable: true,
  not_listable: true,
  plan_limit: true,
  plan_name_taken: true,
  rate_limited: true,
  registration_closed: true,
  sale_exists: true,
  second_factor_rejected: true,
  second_factor_required: true,
  service_unavailable: true,
  source_failed: true,
  source_quota: true,
  still_answering: true,
  storage_full: true,
  submission_has_results: true,
  submission_imported: true,
  too_many_cards: true,
  too_many_destinations: true,
  too_many_filters: true,
  too_many_photos: true,
  too_many_questions: true,
  two_factor_off: true,
  two_factor_on: true,
  unknown: true,
  unknown_game: true,
  unreadable_file: true,
  unusable_photo: true,
  unusable_subscription: true,
  watchlist_full: true,
  weak_password: true,
  wrong_code: true,
  wrong_password: true,
  wrong_product: true,
} satisfies Record<ErrorKey, true>;

function isKnown(code: string): code is ErrorKey {
  return Object.hasOwn(KNOWN, code);
}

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

/** What the proxy answers while the application behind it restarts, such as after an update. */
const NOT_READY = new Set([502, 503, 504]);

export function toApiError(status: number, body: unknown): ApiError {
  const error = (body as Partial<components["schemas"]["ErrorResponse"]> | undefined)?.error;
  const fallback = !error && NOT_READY.has(status) ? "service_unavailable" : "unknown";
  const key = error && isKnown(error.code) ? error.code : fallback;
  return new ApiError(status, key, error?.fields?.map((item) => item.field) ?? [], error?.context);
}

/** Anything that is not an API answer means the request never got one. */
export function errorKey(error: unknown): ErrorKey {
  return error instanceof ApiError ? error.key : "network";
}

const RETRIES = 2;
/** With the growing pauses between them about a minute, which is longer than a restart takes. */
const RETRIES_WHILE_RESTARTING = 6;

/** Whether to ask again for something that was only read. */
export function shouldRetry(failures: number, error: unknown): boolean {
  if (!(error instanceof ApiError)) return failures < RETRIES;
  // Too many pages at once. A second later there is room again.
  if (error.status === 429) return failures < RETRIES;
  if (error.status < 500) return false;
  return failures < (NOT_READY.has(error.status) ? RETRIES_WHILE_RESTARTING : RETRIES);
}
