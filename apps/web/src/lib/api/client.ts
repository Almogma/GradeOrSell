import createClient from "openapi-fetch";
import { toApiError } from "./error";
import type { components, paths } from "./schema";

export type Alert = components["schemas"]["AlertOut"];
export type AlertSettings = components["schemas"]["AlertSettings"];
export type DailySummary = components["schemas"]["SummaryOut"];
export type SummaryMove = components["schemas"]["SummaryMove"];
export type SummaryPicks = components["schemas"]["SummaryPicks"];
export type CurrentUser = components["schemas"]["CurrentUser"];
export type Collection = components["schemas"]["CollectionOut"];
export type Card = components["schemas"]["CardOut"];
export type CardInfo = components["schemas"]["CardInfo"];
export type CardPrice = components["schemas"]["CardPrice"];
export type CardPopulation = components["schemas"]["PopulationOut"];
export type CopyInfo = components["schemas"]["CopyInfo"];
export type Game = components["schemas"]["GameOut"];
export type NewTarget = components["schemas"]["NewTarget"];
export type OwnedSet = components["schemas"]["OwnedSet"];
export type Checklist = components["schemas"]["Checklist"];
export type GradingAssessment = components["schemas"]["GradingAssessment"];
export type ImportJob = components["schemas"]["ImportOut"];
export type ImportPlan = components["schemas"]["ImportPlan"];
export type ImportReview = components["schemas"]["ImportReview"];
export type Destination = components["schemas"]["DestinationOut"];
export type NewSale = components["schemas"]["NewSale"];
export type Advice = components["schemas"]["AdviceOut"];
export type PastAdvice = components["schemas"]["PastAdviceOut"];
export type CardAdvice = components["schemas"]["CardAdvice"];
export type GradedPriceRow = components["schemas"]["PriceRow"];
export type PriceUpdates = components["schemas"]["PriceUpdates"];
export type CardPrices = components["schemas"]["CardPrices"];
export type WorthRow = components["schemas"]["WorthRow"];
export type GradePrice = components["schemas"]["GradePriceOut"];
export type Opportunity = components["schemas"]["OpportunityOut"];
export type OwnResult = components["schemas"]["OwnResult"];
export type ResultInput = components["schemas"]["ResultInput"];
export type Submission = components["schemas"]["SubmissionOut"];
export type SubmissionInput = components["schemas"]["SubmissionInput"];
export type SubmissionItem = components["schemas"]["ItemOut"];
export type SubmissionPage = components["schemas"]["SubmissionPage"];
export type UsualCosts = components["schemas"]["UsualCosts"];
export type Mover = components["schemas"]["MoverOut"];
export type ValueOverTime = components["schemas"]["ValueOverTime"];
export type SavedFilter = components["schemas"]["SavedFilterOut"];
export type OpenSession = components["schemas"]["SessionOut"];
export type SharedValues = components["schemas"]["SharedValues"];
export type Plan = components["schemas"]["PlanOut"];
export type PlanInput = components["schemas"]["PlanInput"];
export type Portfolio = components["schemas"]["Portfolio"];
export type Assessment = components["schemas"]["AssessmentOut"];
export type AssessmentOutcome = components["schemas"]["OutcomeOut"];
export type NewSide = components["schemas"]["NewSide"];
export type Observations = Pick<
  components["schemas"]["NewAssessment"],
  "corners" | "edges" | "surface" | "notes"
>;
export type Preferences = components["schemas"]["Preferences"];
export type PriceProduct = components["schemas"]["Product"];
export type AssistantQuestion = components["schemas"]["QuestionOut"];
export type PastSaleImport = components["schemas"]["PastSaleImport"];
export type SalesPreview = components["schemas"]["SalesPreview"];
export type Sales = components["schemas"]["SalesOut"];
export type CollectedSales = components["schemas"]["CollectedOut"];
export type GradedSales = components["schemas"]["GradedSales"];
export type SalesEntry = components["schemas"]["EntryOut"];
export type SoldCard = components["schemas"]["SoldOut"];
export type SaleSummary = components["schemas"]["SaleSummary"];
export type Confidence = components["schemas"]["ConfidenceOut"];
export type Scenario = components["schemas"]["Scenario"];
export type Integrations = components["schemas"]["Integrations"];
export type Source = components["schemas"]["SourceOut"];
export type TwoFactorSetup = components["schemas"]["TwoFactorSetup"];
export type SystemStatus = components["schemas"]["SystemStatus"];

export const api = createClient<paths>();

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Return the data, or throw an ApiError. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (response.ok) return data as T;
  throw toApiError(response.status, error);
}
