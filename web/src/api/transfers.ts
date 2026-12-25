import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { type ActivityFilters, filterParams, useRecordActivity } from "@/api/activities";
import { type Currency, currency, decimal, getJson, plainDate, sendJson } from "@/api/client";
import { instrumentRefSchema } from "@/api/market";
import { unknownSchema } from "@/api/unknown";

export const directionSchema = z.enum(["TRANSFER_IN", "TRANSFER_OUT"]);

const transferSchema = instrumentRefSchema.extend({
  id: z.number().int(),
  direction: directionSchema,
  date: plainDate,
  account_id: z.number().int(),
  account_name: z.string(),
  portfolio_name: z.string(),
  display_name: z.string().nullable(),
  quantity: decimal,
  basis: decimal.nullable(),
  basis_currency: currency.nullable(),
  acquired: plainDate.nullable(),
  reference: z.string().nullable(),
  market_value: decimal.nullable(),
  market_value_currency: currency.nullable(),
});

const postedSchema = transferSchema.extend({
  position_quantity: decimal.nullable(),
  unknown: unknownSchema.nullable(),
});

export type Direction = z.infer<typeof directionSchema>;
export type Transfer = z.infer<typeof transferSchema>;
export type PostedTransfer = z.infer<typeof postedSchema>;

/** Optional facts left out are unknown. */
export type TransferInput = {
  account_id: number;
  direction: Direction;
  symbol_id: string;
  date: string;
  quantity: string;
  basis?: string;
  basis_currency?: Currency;
  acquired?: string;
  reference?: string;
  market_value?: string;
  market_value_currency?: Currency;
};

export function useTransfers(filters: ActivityFilters) {
  return useQuery({
    queryKey: ["transfers", filters],
    queryFn: () => getJson(`/transfers?${filterParams(filters)}`, z.array(transferSchema)),
    placeholderData: keepPreviousData,
  });
}

export function useRecordTransfer(onSaved: (transfer: PostedTransfer) => void) {
  return useRecordActivity(
    (transfer: TransferInput) => sendJson("POST", "/transfers", transfer, postedSchema),
    onSaved,
  );
}
