import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { type Currency, decimal, getJson, plainDate, sendJson } from "@/api/client";
import { instrumentRefSchema } from "@/api/market";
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

const postedSchema = tradeSchema.extend({ position_quantity: decimal.nullable() });

export type Side = z.infer<typeof sideSchema>;
export type Trade = z.infer<typeof tradeSchema>;
export type PostedTrade = z.infer<typeof postedSchema>;

export type TradeFilters = {
  from?: string;
  to?: string;
  accounts: string[];
  symbols: string[];
  side?: Side;
};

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
  const params = new URLSearchParams({
    page: String(query.page),
    page_size: String(query.pageSize),
  });
  const optional: [string, string | undefined][] = [
    ["from", query.from],
    ["to", query.to],
    ["accounts", query.accounts.join(",") || undefined],
    ["symbols", query.symbols.join(",") || undefined],
    ["side", query.side],
    [
      "sort",
      query.sort.map((sort) => `${sort.key}:${sort.desc ? "desc" : "asc"}`).join(",") || undefined,
    ],
  ];
  for (const [key, value] of optional) {
    if (value) {
      params.set(key, value);
    }
  }
  return params;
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

function useRefresh() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["trades"] }),
      queryClient.invalidateQueries({ queryKey: ["holdings"] }),
    ]);
}

/** `onSaved` runs even if the caller unmounts while the trade is saving. */
export function useEnterTrade(onSaved: (trade: PostedTrade) => void) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (trade: TradeInput) => sendJson("POST", "/trades", trade, postedSchema),
    onSuccess: async (trade) => {
      await refresh();
      onSaved(trade);
    },
  });
}

export function useDeleteTrades() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (target: { ids: number[] } | { all: true }) =>
      sendJson("DELETE", "/trades", target, z.object({ deleted: z.number().int() })),
    onSuccess: refresh,
  });
}
