import { z } from "zod";
import { plainDate } from "@/api/client";

/** The first thing that made a position's value unknown. */
export const unknownSchema = z.object({
  cause: z.enum(["overdrawn", "split", "unreadable", "amount", "rate"]),
  date: plainDate,
  kind: z
    .enum(["BUY", "SELL", "TRANSFER_IN", "TRANSFER_OUT", "STOCK_DIVIDEND", "RETURN_OF_CAPITAL"])
    .nullable(),
});

export type Unknown = z.infer<typeof unknownSchema>;
