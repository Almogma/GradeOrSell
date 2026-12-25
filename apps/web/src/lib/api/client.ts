import createClient from "openapi-fetch";
import { toApiError } from "./error";
import type { components, paths } from "./schema";

export type CurrentUser = components["schemas"]["CurrentUser"];
export type Collection = components["schemas"]["CollectionOut"];
export type Card = components["schemas"]["CardOut"];
export type CardInfo = components["schemas"]["CardInfo"];
export type CopyInfo = components["schemas"]["CopyInfo"];
export type Game = components["schemas"]["GameOut"];
export type ImportJob = components["schemas"]["ImportOut"];
export type ImportPlan = components["schemas"]["ImportPlan"];
export type ImportReview = components["schemas"]["ImportReview"];
export type Assessment = components["schemas"]["AssessmentOut"];
export type AssessmentOutcome = components["schemas"]["OutcomeOut"];
export type NewSide = components["schemas"]["NewSide"];
export type Observations = Pick<
  components["schemas"]["NewAssessment"],
  "corners" | "edges" | "surface" | "notes"
>;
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
