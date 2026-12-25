import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { type ActivityFilters, filterParams, useRecordActivity } from "@/api/activities";
import { type Currency, decimal, getJson, plainDate, sendJson } from "@/api/client";
import { instrumentRefSchema } from "@/api/market";
import { unknownSchema } from "@/api/unknown";
import type { Sort } from "@/lib/sort";

const sideSchema = z.enum(["BUY", "SELL"]);

const tradeSchema = instrumentRefSchema.extend({
  id: z.number().int(),
  trade_date: plainDate,
  display_name: z.string().nullable(),
  account_id: z.number().int(),
  account_name: z.string(),
  portfolio_name: z.string(),
  side: sideSchema,
  quantity: decimal,
  price: decimal.nullable(),
  commission: decimal.nullable(),
  total_cost: decimal.nullable(),
  net_proceeds: decimal.nullable(),
  fx_rate_to_cad: decimal.nullable(),
  realized_pnl: decimal.nullable(),
});

const tradesSchema = z.object({
  trades: z.array(tradeSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
});

const postedSchema = tradeSchema.extend({
  position_quantity: decimal.nullable(),
  unknown: unknownSchema.nullable(),
});

export type Side = z.infer<typeof sideSchema>;
export type Trade = z.infer<typeof tradeSchema>;
export type PostedTrade = z.infer<typeof postedSchema>;

export type TradeFilters = ActivityFilters & { symbols: string[]; side?: Side };

export type TradeQuery = TradeFilters & { page: number; pageSize: number; sort: Sort[] };

export type TradeInput = {
  account_id: number;
  symbol: string;
  currency: Currency;
  side: Side;
  trade_date: string;
  quantity: string;
  price: string;
  commission: string;
  fx_rate_to_cad?: string;
};

function searchParams(query: TradeQuery): URLSearchParams {
  return filterParams(query, {
    page: String(query.page),
    page_size: String(query.pageSize),
    symbols: query.symbols.join(","),
    side: query.side,
    sort: query.sort.map((sort) => `${sort.key}:${sort.desc ? "desc" : "asc"}`).join(","),
  });
}

export function useTrades(query: TradeQuery) {
  return useQuery({
    queryKey: ["trades", "list", query],
    queryFn: () => getJson(`/trades?${searchParams(query)}`, tradesSchema),
    placeholderData: keepPreviousData,
  });
}

export function useTradeSymbols() {
  return useQuery({
    queryKey: ["trades", "symbols"],
    queryFn: () => getJson("/trades/symbols", z.array(instrumentRefSchema)),
  });
}

export function useEnterTrade(onSaved: (trade: PostedTrade) => void) {
  return useRecordActivity(
    (trade: TradeInput) => sendJson("POST", "/trades", trade, postedSchema),
    onSaved,
  );
}
