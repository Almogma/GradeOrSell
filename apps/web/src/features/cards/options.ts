import type { CardInfo, CopyInfo } from "@/lib/api/client";

export const languages = [
  "en",
  "ja",
  "zh-Hans",
  "zh-Hant",
  "ko",
  "fr",
  "de",
  "it",
  "es",
  "pt",
  "th",
  "id",
] as const satisfies readonly CardInfo["language"][];

export const currencies = [
  "USD",
  "EUR",
  "GBP",
  "ILS",
  "JPY",
  "AUD",
  "CAD",
  "CHF",
] as const satisfies readonly NonNullable<CopyInfo["currency"]>[];

export const conditions = [
  "near_mint",
  "lightly_played",
  "moderately_played",
  "heavily_played",
  "damaged",
] as const satisfies readonly NonNullable<CopyInfo["condition"]>[];

export const gradingCompanies = [
  "PSA",
  "BGS",
  "CGC",
  "SGC",
  "TAG",
  "ACE",
  "Other",
] as const satisfies readonly NonNullable<CopyInfo["grading_company"]>[];

/** 10, 9.5, 9, down to 1. */
export const grades = Array.from({ length: 19 }, (_, step) => String(10 - step / 2));
