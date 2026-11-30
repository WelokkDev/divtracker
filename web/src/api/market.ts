import { keepPreviousData, queryOptions, useMutation, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { decimal, getJson, plainDate, sendJson } from "@/api/client";

const providerSchema = z.object({
  key: z.string(),
  name: z.string(),
  synthetic: z.boolean(),
});

const listingSchema = z.object({
  symbol: z.string(),
  currency: z.enum(["USD", "CAD"]),
  name: z.string().nullable(),
});

export const instrumentSchema = z.object({
  symbol_id: z.string(),
  symbol: z.string(),
  currency: z.enum(["USD", "CAD"]),
  display_name: z.string().nullable(),
  price: decimal.nullable(),
  change_pct: decimal.nullable(),
  ttm_paid: decimal.nullable(),
  ttm_yield: decimal.nullable(),
});

const barSchema = z.object({
  date: plainDate,
  open: decimal.nullable(),
  high: decimal.nullable(),
  low: decimal.nullable(),
  close: decimal,
  volume: z.number().int().nullable(),
});

const paymentSchema = z.object({
  ex_date: plainDate,
  pay_date: plainDate.nullable(),
  amount: decimal,
  currency: z.string(),
  change: decimal.nullable(),
});

const dividendYearSchema = z.object({
  year: z.string(),
  total: decimal,
  payments: z.number().int(),
  to_date: z.boolean(),
});

const dividendsSchema = z.object({
  frequency: z
    .enum(["Weekly", "Semi-Monthly", "Monthly", "Quarterly", "Semi-Annual", "Annual"])
    .nullable(),
  pattern: z.enum(["Stable", "Variable"]).nullable(),
  payments: z.array(paymentSchema),
  years: z.array(dividendYearSchema).nullable(),
});

export type Listing = z.infer<typeof listingSchema>;
export type Instrument = z.infer<typeof instrumentSchema>;
export type Bar = z.infer<typeof barSchema>;
export type Payment = z.infer<typeof paymentSchema>;
export type DividendYear = z.infer<typeof dividendYearSchema>;
export type HistoryPeriod = { range: string } | { from: string; to: string };

export function useProvider() {
  return useQuery({
    queryKey: ["market", "provider"],
    queryFn: () => getJson("/market/provider", providerSchema),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export const instrumentQuery = (symbolId: string) =>
  queryOptions({
    queryKey: ["market", "instruments", symbolId],
    queryFn: () => getJson(`/market/instruments/${encodeURIComponent(symbolId)}`, instrumentSchema),
  });

export function useHistory(symbolId: string, period: HistoryPeriod) {
  return useQuery({
    queryKey: ["market", "history", symbolId, period],
    queryFn: () =>
      getJson(
        `/market/history/${encodeURIComponent(symbolId)}?${new URLSearchParams(period)}`,
        z.array(barSchema),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useDividends(symbolId: string) {
  return useQuery({
    queryKey: ["market", "dividends", symbolId],
    queryFn: () => getJson(`/market/dividends/${encodeURIComponent(symbolId)}`, dividendsSchema),
  });
}

/** A POST because it calls the provider. */
export function useLookup() {
  return useMutation({
    mutationFn: (symbol: string) =>
      sendJson("POST", "/market/lookup", { symbol }, z.array(listingSchema)),
  });
}
