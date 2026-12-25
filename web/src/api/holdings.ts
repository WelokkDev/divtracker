import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { type Currency, decimal, getJson } from "@/api/client";
import { instrumentRefSchema } from "@/api/market";
import { unknownSchema } from "@/api/unknown";

const holdingSchema = instrumentRefSchema.extend({
  account_id: z.number().int(),
  account_name: z.string(),
  portfolio_name: z.string(),
  display_name: z.string().nullable(),
  quantity: decimal.nullable(),
  avg_cost: decimal.nullable(),
  cost_basis: decimal.nullable(),
  price: decimal.nullable(),
  change_pct: decimal.nullable(),
  market_value_cad: decimal.nullable(),
  cost_basis_cad: decimal.nullable(),
  unrealized_pnl_cad: decimal.nullable(),
  unrealized_pnl_pct: decimal.nullable(),
  realized_pnl_cad: decimal.nullable(),
  unknown: unknownSchema.nullable(),
});

const summarySchema = z.object({
  total_market_value_cad: decimal.nullable(),
  total_cost_basis_cad: decimal.nullable(),
  total_unrealized_pnl_cad: decimal.nullable(),
  total_unrealized_pnl_pct: decimal.nullable(),
  open_positions: z.number().int(),
  accounts: z.number().int(),
  market_value_positions: z.number().int(),
  cost_basis_positions: z.number().int(),
  unrealized_positions: z.number().int(),
  unknown_quantity: z.number().int(),
  unknown_basis: z.number().int(),
  no_quote: z.number().int(),
  fx_usd_cad: decimal.nullable(),
  quotes_as_of: z.string().nullable(),
});

const holdingsSchema = z.object({ holdings: z.array(holdingSchema), summary: summarySchema });

export type Holding = z.infer<typeof holdingSchema>;
export type HoldingsSummary = z.infer<typeof summarySchema>;

export type HoldingsQuery = {
  accounts: string[];
  currency?: Currency;
  includeClosed: boolean;
};

export function useHoldings(query: HoldingsQuery) {
  const params = new URLSearchParams({ include_closed: String(query.includeClosed) });
  if (query.accounts.length > 0) {
    params.set("accounts", query.accounts.join(","));
  }
  if (query.currency) {
    params.set("currency", query.currency);
  }
  return useQuery({
    queryKey: ["holdings", query],
    queryFn: () => getJson(`/holdings?${params}`, holdingsSchema),
    placeholderData: keepPreviousData,
  });
}
