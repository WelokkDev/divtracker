import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { type ActivityFilters, filterParams, useRecordActivity } from "@/api/activities";
import { type Currency, currency, decimal, getJson, plainDate, sendJson } from "@/api/client";
import { instrumentRefSchema } from "@/api/market";

export const INCOME_TYPES = [
  "DIVIDEND",
  "DISTRIBUTION",
  "RETURN_OF_CAPITAL",
  "STOCK_DIVIDEND",
  "PAYMENT_IN_LIEU",
  "INTEREST",
  "OTHER_INCOME",
] as const;

export const incomeTypeSchema = z.enum(INCOME_TYPES);

const amountSchema = z.object({ value: decimal, currency, derived: z.boolean() });

const incomeSchema = z.object({
  id: z.number().int(),
  event_type: incomeTypeSchema,
  date: plainDate,
  account_id: z.number().int(),
  account_name: z.string(),
  portfolio_name: z.string(),
  security: instrumentRefSchema.extend({ display_name: z.string().nullable() }).nullable(),
  /** The payment's, which may differ from the security's. */
  currency: currency.nullable(),
  gross: amountSchema.nullable(),
  net: amountSchema.nullable(),
  withholding: amountSchema.nullable(),
  amount: amountSchema.nullable(),
  consistent: z.boolean().nullable(),
  quantity: decimal.nullable(),
  reported_value: amountSchema.nullable(),
  cash_in_lieu: amountSchema.nullable(),
  per_share_rate: decimal.nullable(),
  ex_date: plainDate.nullable(),
  pay_date: plainDate.nullable(),
  fx_rate_to_cad: decimal.nullable(),
});

const categorySchema = z.enum([
  "cash_distribution",
  "return_of_capital",
  "stock_dividend",
  "interest",
  "other_income",
]);

const counts = {
  event_count: z.number().int(),
  known_count: z.number().int(),
  unknown_count: z.number().int(),
  unscoped_unknown_count: z.number().int(),
};

const subtotalSchema = z.object({
  category: categorySchema,
  metric: z.string(),
  scope: z.string(),
  ...counts,
  derived_count: z.number().int(),
  known_sum: decimal,
  total: decimal.nullable(),
});

const coverageSchema = z.object({
  category: categorySchema,
  metric: z.string(),
  ...counts,
  scopes: z.array(z.string()),
});

const incomeListSchema = z.object({
  items: z.array(incomeSchema),
  summary: z.object({
    event_count: z.number().int(),
    inconsistent_count: z.number().int(),
    subtotals: z.array(subtotalSchema),
    coverage: z.array(coverageSchema),
  }),
});

export type IncomeType = z.infer<typeof incomeTypeSchema>;
export type Amount = z.infer<typeof amountSchema>;
export type Income = z.infer<typeof incomeSchema>;
export type Category = z.infer<typeof categorySchema>;
export type Subtotal = z.infer<typeof subtotalSchema>;
export type IncomeSummary = z.infer<typeof incomeListSchema>["summary"];

/** Amounts are decimal strings. A fact left out is unknown, never 0. */
export type IncomeInput = {
  account_id: number;
  event_type: IncomeType;
  date: string;
  symbol_id?: string;
  currency?: Currency;
} & Partial<Record<IncomeFact, string>>;

export type IncomeFact =
  | "gross_amount"
  | "net_amount"
  | "amount"
  | "withholding_tax_amount"
  | "withholding_tax_currency"
  | "per_share_rate"
  | "ex_date"
  | "pay_date"
  | "quantity"
  | "reported_value_amount"
  | "reported_value_currency"
  | "cash_in_lieu_amount"
  | "cash_in_lieu_currency"
  | "fx_rate_to_cad";

export function useIncome(filters: ActivityFilters) {
  return useQuery({
    queryKey: ["income", filters],
    queryFn: () => getJson(`/income?${filterParams(filters)}`, incomeListSchema),
    placeholderData: keepPreviousData,
  });
}

export function useRecordIncome(onSaved: (income: Income) => void) {
  return useRecordActivity(
    (income: IncomeInput) => sendJson("POST", "/income", income, incomeSchema),
    onSaved,
  );
}
